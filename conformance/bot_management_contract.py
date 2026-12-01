"""Exact bot-management changes allowed in baseline comparisons."""

from update_contract import UPDATE_FILE


PRE_BOT_MANAGEMENT = "69dbd86d2f31a68e6db020cba82326022d60e05a"
BOTS_FILE = "tinkle/v1/bots.proto"
BOT_TYPES_FILE = "tinkle/v1/bot_types.proto"
BOT_UPDATES_FILE = "tinkle/v1/bot_updates.proto"
GATEWAY_FILE = "tinkle/v1/bot_api.proto"
BOT_FILES = {BOTS_FILE, BOT_TYPES_FILE, BOT_UPDATES_FILE}

METHOD_RENAMES = {
    "ResetCommands": "ClearCommands",
    "SetMenuButton": "SetLaunchTarget",
    "GetMenuButton": "GetLaunchTarget",
    "SetGroupDefaultAdminScopes": "SetRequestedGroupScopes",
    "SetBroadcastDefaultAdminScopes": "SetRequestedBroadcastScopes",
    "SetInfo": "UpdateBotProfile",
    "GetInfo": "GetBotProfile",
    "ToggleUsername": "SetUsernameActive",
    "ReorderUsernames": "SetUsernameOrder",
    "GetOwnedBots": "ListOwnedBots",
    "CanSendMessage": "CanMessageMe",
    "AllowSendMessage": "AllowMessagesFrom",
}
BRIDGE_METHODS = {"SendCustomRequest", "AnswerWebhookQuery"}
BRIDGE_TYPES = {name + suffix for name in BRIDGE_METHODS for suffix in ("Request", "Response")}

TYPE_RENAMES = {
    **{old + suffix: new + suffix for old, new in METHOD_RENAMES.items() for suffix in ("Request", "Response")},
    "BotCommandScopeDefault": "BotCommandScopeFallback",
    "BotCommandScopeAllPrivateChats": "BotCommandScopeDirectChats",
    "BotCommandScopeAllGroupChats": "BotCommandScopeGroupChats",
    "BotCommandScopeAllChatAdministrators": "BotCommandScopeChatAdministrators",
    "BotMenuButton": "BotLaunchTarget",
    "BotMenuButtonDefault": "BotLaunchTargetDefault",
    "BotMenuButtonCommands": "BotLaunchTargetCommandList",
    "BotMenuButtonMiniApp": "BotLaunchTargetMiniApp",
    "BotInfo": "LocalizedBotProfile",
    "BotMenuChanged": "BotLaunchTargetChanged",
}
QUALIFIED_RENAMES = {f".tinkle.v1.{old}": f".tinkle.v1.{new}" for old, new in TYPE_RENAMES.items()}

LANGUAGE_TAG_RENAME = {"lang_code": "language_tag"}
PROFILE_FIELDS = {"name": "display_name", "about": "profile_summary", "description": "start_screen_description"}
FIELD_RENAMES = {
    "BotCommand": {"command": "name"},
    "BotCommandScope": {"scope_default": "fallback", "all_private_chats": "direct_chats",
                        "all_group_chats": "group_chats", "all_chat_administrators": "chat_administrators"},
    "SetCommandsRequest": LANGUAGE_TAG_RENAME,
    "GetCommandsRequest": LANGUAGE_TAG_RENAME,
    "ResetCommandsRequest": LANGUAGE_TAG_RENAME,
    "BotMenuButton": {"button_default": "platform_default", "button_commands": "command_list",
                      "button_mini_app": "mini_app"},
    "BotMenuButtonMiniApp": {"text": "label"},
    "SetMenuButtonRequest": {"button": "launch_target"},
    "GetMenuButtonResponse": {"button": "launch_target"},
    "BotInfo": PROFILE_FIELDS,
    "SetInfoRequest": dict(PROFILE_FIELDS, lang_code="language_tag"),
    "GetInfoRequest": LANGUAGE_TAG_RENAME,
    "GetInfoResponse": {"info": "profile", "group_default_admin_scopes": "requested_group_scopes",
                        "broadcast_default_admin_scopes": "requested_broadcast_scopes"},
    "BotCommandsChanged": LANGUAGE_TAG_RENAME,
    "BotChanged": LANGUAGE_TAG_RENAME,
    "Update": {"bot_menu_changed": "bot_launch_target_changed"},
}

ONEOF_RENAMES = {
    "BotMenuButton": {"button": "target"},
    # Proto3 optional fields have synthetic oneofs in the descriptor.
    "SetInfoRequest": {"_" + old: "_" + new for old, new in PROFILE_FIELDS.items()},
    "BotChanged": {"_lang_code": "_language_tag"},
}


def _rename_message(message):
    name = message["name"]
    renamed = message.copy()
    renamed["name"] = TYPE_RENAMES.get(name, name)
    if "field" in message:
        renamed["field"] = []
        for old in message["field"]:
            field = dict(old)
            new = FIELD_RENAMES.get(name, {}).get(old["name"])
            if new:
                head, *tail = new.split("_")
                field.update(name=new, jsonName=new if name == "Update" else head + "".join(s.title() for s in tail))
            if old.get("typeName") in QUALIFIED_RENAMES:
                field["typeName"] = QUALIFIED_RENAMES[old["typeName"]]
            renamed["field"].append(field)
    if name in ONEOF_RENAMES and "oneofDecl" in message:
        names = ONEOF_RENAMES[name]
        renamed["oneofDecl"] = [dict(o, name=names.get(o["name"], o["name"])) for o in message["oneofDecl"]]
    return renamed


def _rename_method(method):
    return dict(method, name=METHOD_RENAMES.get(method["name"], method["name"]),
                inputType=QUALIFIED_RENAMES.get(method["inputType"], method["inputType"]),
                outputType=QUALIFIED_RENAMES.get(method["outputType"], method["outputType"]))


def project_bot_management(image):
    """Normalize baseline inputs only; keep tags and all unlisted descriptors intact."""
    projected = []
    for proto in image["file"]:
        path = proto["name"]
        if path == GATEWAY_FILE:
            continue
        if path in BOT_FILES:
            updated = proto.copy()
            updated["messageType"] = [_rename_message(m) for m in proto["messageType"]
                                      if not (path == BOTS_FILE and m["name"] in BRIDGE_TYPES)]
            if path == BOTS_FILE:
                updated["service"] = [dict(s, method=[_rename_method(m) for m in s["method"]
                                                      if m["name"] not in BRIDGE_METHODS])
                                      if s["name"] == "BotsService" else s for s in proto["service"]]
            proto = updated
        elif path == UPDATE_FILE:
            proto = dict(proto, messageType=[_rename_message(m) if m["name"] == "Update" else m
                                             for m in proto["messageType"]])
        projected.append(proto)
    return dict(image, file=projected)
