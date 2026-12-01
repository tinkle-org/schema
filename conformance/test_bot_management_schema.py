"""Current bot-management descriptors, retirements and Buf codec behavior."""

import json

import test_files_schema as files
from bot_management_contract import (BOT_FILES, BOTS_FILE, BRIDGE_METHODS, BRIDGE_TYPES, GATEWAY_FILE,
                                     PRE_BOT_MANAGEMENT, TYPE_RENAMES, project_bot_management)
from test_updates_schema import declarations
from update_contract import UPDATE_FILE


LARGE_ID = "9007199254740993"


class BotManagementSchemaTests(files.BufSchemaTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.previous_image = json.loads(files.run_buf(
            "build", ".git#ref=" + PRE_BOT_MANAGEMENT, "--exclude-source-info",
            "--as-file-descriptor-set", "-o", "-#format=json").stdout)
        cls.current_image = json.loads(cls.image_path.read_bytes())
        cls.current = declarations(cls.current_image)

    def test_exact_management_descriptors(self):
        """Compare all owned symbols, ordered unary methods and unchanged field tags."""
        expected = declarations(project_bot_management(self.previous_image))
        for kind in expected:
            prior = {n: d for n, d in expected[kind].items() if d[0] in BOT_FILES}
            current = {n: d for n, d in self.current[kind].items() if d[0] in BOT_FILES}
            self.assertEqual(prior.keys(), current.keys(), kind)
            for name, descriptor in prior.items():
                with self.subTest(declaration=name):
                    self.assertEqual(descriptor, current[name])

    def test_retired_gateway_and_bridge_symbols_do_not_move(self):
        self.assertFalse((files.REPO_ROOT / GATEWAY_FILE).exists())
        self.assertNotIn(GATEWAY_FILE, {f["name"] for f in self.current_image["file"]})
        previous = declarations(self.previous_image)
        for kind in previous:
            retired = {n for n, (path, _) in previous[kind].items() if path == GATEWAY_FILE}
            if kind == "message":
                retired.update("tinkle.v1." + n for n in BRIDGE_TYPES | TYPE_RENAMES.keys())
            self.assertEqual(set(), retired & self.current[kind].keys(), kind)
        for _, service in self.current["service"].values():
            self.assertFalse(BRIDGE_METHODS & {m["name"] for m in service["method"]}, service["name"])

    def test_current_image_needs_no_baseline_projection(self):
        """The same baseline logic must also work when main contains this contract."""
        self.assertEqual(self.current_image, project_bot_management(self.current_image))

    def test_messaging_grant_is_documented_as_one_way(self):
        text = (files.REPO_ROOT / BOTS_FILE).read_text()
        self.assertIn("One-way grant; no revocation RPC exists.", text)

    def test_bot_update_cases_keep_tags_and_explicit_json_names(self):
        fields = self.descriptor("Update", UPDATE_FILE)["field"]
        for name, key, tag, payload in (
            ("BotCommandsChanged", "bot_commands_changed", 48,
             {"botId": LARGE_ID, "scope": {"fallback": {}}, "languageTag": "en-GB"}),
            ("BotLaunchTargetChanged", "bot_launch_target_changed", 49,
             {"botId": LARGE_ID, "userId": "7"}),
            ("BotChanged", "bot_changed", 50, {"botId": LARGE_ID, "languageTag": ""}),
        ):
            with self.subTest(case=key):
                self.assertEqual({"name": key, "jsonName": key, "number": tag, "label": "LABEL_OPTIONAL",
                                  "type": "TYPE_MESSAGE", "typeName": ".tinkle.v1." + name, "oneofIndex": 0},
                                 fields[tag - 1])
                self.assertEqual({key: payload}, self.round_trip({key: payload}, "Update"))
        default_language = self.encode({"bot_changed": {"botId": LARGE_ID, "languageTag": ""}}, "Update")
        username_change = self.encode({"bot_changed": {"botId": LARGE_ID}}, "Update")
        self.assertNotEqual(default_language, username_change)

    def test_command_list_round_trips(self):
        empty_list = {"botId": LARGE_ID, "scope": {"fallback": {}}}
        self.assertEqual(empty_list, self.round_trip(dict(empty_list, commands=[]), "SetCommandsRequest"))
        commands = [{"name": "help", "description": "Show help"},
                    {"name": "rules", "description": "Show chat rules"}]
        for scope in ({"fallback": {}}, {"directChats": {}}, {"groupChats": {}},
                      {"chatAdministrators": {}}, {"chat": {"chatId": LARGE_ID}},
                      {"chatParticipant": {"chatId": LARGE_ID, "userId": "7"}}):
            selection = {"botId": LARGE_ID, "scope": scope, "languageTag": "en-GB"}
            with self.subTest(scope=scope):
                fixture = dict(selection, commands=commands)
                self.assertEqual(fixture, self.round_trip(fixture, "SetCommandsRequest"))
                self.assertEqual(selection, self.round_trip(selection, "GetCommandsRequest"))
                self.assertEqual(selection, self.round_trip(selection, "ClearCommandsRequest"))
        response = {"commands": commands}
        self.assertEqual(response, self.round_trip(response, "GetCommandsResponse"))
        self.assertNotEqual(0, self.convert({"fallback": {}, "directChats": {}},
                                            "BotCommandScope", check=False).returncode)

    def test_launch_and_profile_round_trips(self):
        for target in ({"platformDefault": {}}, {"commandList": {}},
                       {"miniApp": {"label": "Open", "url": "https://example.test"}}):
            fixture = {"botId": LARGE_ID, "launchTarget": target}
            self.assertEqual(fixture, self.round_trip(fixture, "SetLaunchTargetRequest"))
        profile = {"botId": LARGE_ID, "languageTag": "en-GB", "displayName": "Fixture bot",
                   "profileSummary": "", "startScreenDescription": "Welcome"}
        self.assertEqual(profile, self.round_trip(profile, "UpdateBotProfileRequest"))
        self.assertNotEqual(0, self.convert({"platformDefault": {}, "commandList": {}},
                                            "BotLaunchTarget", check=False).returncode)
