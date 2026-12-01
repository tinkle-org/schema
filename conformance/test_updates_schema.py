"""Compare public descriptors against origin/main, with narrow planned changes."""

import json
from pathlib import Path
import unittest

from test_contract_completion import FIELD_NAMES, RPC_NAMES
from test_files_schema import reset_descriptor_numbers, run_buf
from test_thumbnail_schema import THUMBNAILS
from update_contract import (CALL_METHODS, CASE_FILES, DIRECT_BOT_METHOD_ADDITIONS,
                             DIRECT_MESSAGE_RECOVERY_FILE, NEW_SERVICE_METHODS, RETIRED_CONNECTIVITY_NAME,
                             RETIRED_PRESENCE_TYPES,
                             SOCIAL_UPDATE_RESPONSES, UPDATES_FILE, UPDATE_RESPONSES, current_filename,
                             with_current_service_methods, with_user_presence)


# Files and declarations excluded from the baseline-collision comparison,
# because the in-flight branch stack intentionally changes them. files.proto
# and media.proto are file-level additions of the file-transfer contract
# (FilesService plus shared media metadata/attributes/thumbnails). The
# declaration sets cover (1) the reconciliation additions, (2) the
# PeerInput → Target rename touching common/messages/contacts, and (3) the
# *Source media-construction renames touching messages/bot_api/channels plus
# the additive Photo/Document/UserPhoto/StickerView and bot send-request
# changes. Anything else drifting from origin/main fails the suite. Trim
# entries on branches that touch other files, and drop entries once included
# in origin/main.
# connection.proto and auth.proto are independently pinned by
# test_connection_schema.py, including sign-in's compact reset numbering
# and the recoverable enrollment replacement. Other account fields stay covered.
# The replacement update service is pinned by test_update_contract_schema.py.
CHANGED_FILES = {
    "tinkle/v1/files.proto", "tinkle/v1/media.proto",
    "tinkle/v1/connection.proto",
    "tinkle/v1/auth.proto",
    UPDATES_FILE,
}
CHANGED_DECLARATIONS = {
    # The exact update inventory is pinned by test_update_contract_schema.py.
    "tinkle.v1.Update",
    "tinkle.v1.SetDraftRequest", "tinkle.v1.SetDialogPinRequest", "tinkle.v1.MoveDialogToSpaceRequest",
    "tinkle.v1.OwnedBot", "tinkle.v1.GetInfoResponse",
    "tinkle.v1.MessageRemoval", "tinkle.v1.MessageRemovalScope", "tinkle.v1.ReadScope",
    # Session review additions are pinned by test_account_schema.py; all other
    # account declarations remain in the baseline comparison.
    "tinkle.v1.AccountService",
    "tinkle.v1.Session",
    "tinkle.v1.ConfirmSessionRequest",
    "tinkle.v1.ConfirmSessionResponse",
    "tinkle.v1.SessionChanged",
    "tinkle.v1.PeerInput",
    "tinkle.v1.Target",
    "tinkle.v1.Message",
    "tinkle.v1.Dialog",
    "tinkle.v1.GetHistoryRequest",
    "tinkle.v1.GetHistoryResponse",
    "tinkle.v1.MessagesService",
    "tinkle.v1.GetMessagesRequest",
    "tinkle.v1.GetMessagesResponse",
    "tinkle.v1.GetTargetChangesRequest",
    "tinkle.v1.GetTargetChangesResponse",
    "tinkle.v1.TargetChange",
    "tinkle.v1.TargetChangeKind",
    "tinkle.v1.ReadHistoryRequest",
    "tinkle.v1.DeleteHistoryRequest",
    "tinkle.v1.DeleteMessagesRequest",
    "tinkle.v1.SetHistoryTTLRequest",
    "tinkle.v1.UpdatePinnedMessageRequest",
    "tinkle.v1.UnpinAllMessagesRequest",
    "tinkle.v1.SendMessageRequest",
    "tinkle.v1.SendMediaRequest",
    "tinkle.v1.SendMultiMediaRequest",
    "tinkle.v1.EditMessageRequest",
    "tinkle.v1.SetTypingRequest",
    "tinkle.v1.SendStartBotRequest",
    "tinkle.v1.SearchRequest",
    "tinkle.v1.GetMessagesReactionsRequest",
    "tinkle.v1.GetMessageReactionsListRequest",
    "tinkle.v1.SendReactionRequest",
    "tinkle.v1.GetUnreadMentionsRequest",
    "tinkle.v1.ReadMentionsRequest",
    "tinkle.v1.GetUnreadReactionsRequest",
    "tinkle.v1.ReadReactionsRequest",
    "tinkle.v1.SendVoteRequest",
    "tinkle.v1.GetPollVotesRequest",
    "tinkle.v1.GetPollResultsRequest",
    "tinkle.v1.ReadThreadRequest",
    "tinkle.v1.GetThreadMessageRequest",
    "tinkle.v1.BlockRequest",
    "tinkle.v1.UnblockRequest",
    # *Source renames: names retired from the baseline.
    "tinkle.v1.MediaInput",
    "tinkle.v1.InputPhoto",
    "tinkle.v1.InputDocument",
    "tinkle.v1.InputGeoPoint",
    "tinkle.v1.InputMessageContact",
    "tinkle.v1.InputPoll",
    "tinkle.v1.PhotoInput",
    "tinkle.v1.SingleMediaInput",
    "tinkle.v1.InputMedia",
    # *Source renames and typed media additions: names introduced by the branch.
    "tinkle.v1.MediaSource",
    "tinkle.v1.PhotoSource",
    "tinkle.v1.DocumentSource",
    "tinkle.v1.GeoPointSource",
    "tinkle.v1.ContactSource",
    "tinkle.v1.PollSource",
    "tinkle.v1.VideoSource",
    "tinkle.v1.AudioSource",
    "tinkle.v1.VoiceSource",
    "tinkle.v1.StickerSource",
    "tinkle.v1.ChatPhotoSource",
    "tinkle.v1.SingleMediaSource",
    "tinkle.v1.BotMediaSource",
    "tinkle.v1.MediaAttribute",
    "tinkle.v1.AnimatedAttribute",
    # Canonical file references, metadata, thumbnails, and typed bot
    # alternatives extending the declarations below.
    "tinkle.v1.Photo",
    "tinkle.v1.Document",
    "tinkle.v1.UserPhoto",
    "tinkle.v1.StickerView",
    "tinkle.v1.EditChatPhotoRequest",
    "tinkle.v1.EditPhotoRequest",
    "tinkle.v1.SendPhotoRequest",
    "tinkle.v1.SendDocumentRequest",
    "tinkle.v1.SendVideoRequest",
    "tinkle.v1.SendAudioRequest",
    "tinkle.v1.SendVoiceRequest",
    "tinkle.v1.SendStickerRequest",
    "tinkle.v1.EditMessageMediaRequest",
    # Additive messaging/media-authoring contract, pinned by
    # test_messaging_media_schema.py and test_files_schema.py.
    "tinkle.v1.MessageScheduledState",
    "tinkle.v1.MessageChanged",
    "tinkle.v1.TypingChanged",
    "tinkle.v1.ReplyInput",
    "tinkle.v1.MessageTextEntity",
    # Shared rich text and search metadata are pinned by test_entities_search_schema.py.
    "tinkle.v1.MessageTextEntityType",
    "tinkle.v1.MessageEntity",
    "tinkle.v1.MessageEntityType",
    "tinkle.v1.Entity",
    "tinkle.v1.EntityType",
    "tinkle.v1.DraftMessage",
    "tinkle.v1.MessageReplyHeader",
    "tinkle.v1.EditUserInfoRequest",
    "tinkle.v1.WorkforceUserInfo",
    "tinkle.v1.SearchSource",
    "tinkle.v1.SearchCoverage",
    "tinkle.v1.Reaction",
    "tinkle.v1.Poll",
    "tinkle.v1.PollResults",
    "tinkle.v1.PollAnswerResult",
    "tinkle.v1.SearchResponse",
    "tinkle.v1.PackKind",
    "tinkle.v1.StickersService",
    "tinkle.v1.StickerPackPreview",
    "tinkle.v1.StickerPackDetail",
    "tinkle.v1.GetInstalledPacksRequest",
    "tinkle.v1.SearchPacksRequest",
    "tinkle.v1.GetArchivedPacksRequest",
    "tinkle.v1.StickerAssetSource",
    "tinkle.v1.CreateStickerAssetRequest",
    "tinkle.v1.CreateStickerAssetResponse",
    "tinkle.v1.UpdateStickerAssetRequest",
    "tinkle.v1.UpdateStickerAssetResponse",
    "tinkle.v1.DeleteStickerAssetRequest",
    "tinkle.v1.DeleteStickerAssetResponse",
    "tinkle.v1.GetStickerAssetsRequest",
    "tinkle.v1.GetStickerAssetsResponse",
    "tinkle.v1.GetOwnedPacksRequest",
    "tinkle.v1.GetOwnedPacksResponse",
    "tinkle.v1.CreatePackRequest",
    "tinkle.v1.CreatePackResponse",
    "tinkle.v1.UpdatePackRequest",
    "tinkle.v1.UpdatePackResponse",
    "tinkle.v1.DeletePackRequest",
    "tinkle.v1.DeletePackResponse",
    "tinkle.v1.AddPackAssetRequest",
    "tinkle.v1.AddPackAssetResponse",
    "tinkle.v1.RemovePackAssetRequest",
    "tinkle.v1.RemovePackAssetResponse",
    "tinkle.v1.ReorderPackAssetsRequest",
    "tinkle.v1.ReorderPackAssetsResponse",
    "tinkle.v1.PublishPackRequest",
    "tinkle.v1.PublishPackResponse",
    "tinkle.v1.UnpublishPackRequest",
    "tinkle.v1.UnpublishPackResponse",
    "tinkle.v1.ProfilePhotoSource",
    "tinkle.v1.ProfilePhoto",
    "tinkle.v1.SetProfilePhotoRequest",
    "tinkle.v1.SetProfilePhotoResponse",
    "tinkle.v1.GetProfilePhotosRequest",
    "tinkle.v1.GetProfilePhotosResponse",
    "tinkle.v1.SelectProfilePhotoRequest",
    "tinkle.v1.SelectProfilePhotoResponse",
    "tinkle.v1.DeleteProfilePhotoRequest",
    "tinkle.v1.DeleteProfilePhotoResponse",
}

# Scoped descriptor changes are pinned by the contract completion suite.
CHANGED_DECLARATIONS.update({
    "tinkle.v1." + name + suffix
    for pair in RPC_NAMES.items() for name in pair for suffix in ("Request", "Response")
})
CHANGED_DECLARATIONS.update({"tinkle.v1." + name for name in (
    "AlbumItem", "ChatPhoto", "ChatRestrictedScope", "PinScope", "ChatComplete", "ChatDetails",
    "DeleteHistoryResponse", "ToggleFavoriteStickerRequest",
)})
CHANGED_DECLARATIONS.update("tinkle.v1." + name for name in UPDATE_RESPONSES - SOCIAL_UPDATE_RESPONSES)
CHANGED_DECLARATIONS.update("tinkle.v1." + name for name, path in CASE_FILES.items()
                            if path != "tinkle/v1/social_updates.proto")

SOCIAL_FILES = {f"tinkle/v1/{name}.proto" for name in
                ("social", "social_types", "daily_types", "post_types", "social_updates")}

# Allow only named additions in their owning files until origin/main contains them.
NEW_DECLARATIONS = {
    "analytics_types": "AnalyticsMessageRef AnalyticsSubject AnalyticsPeriod AnalyticsCount AnalyticsMetric "
                       "ChannelStats GroupStats MessageStats DailyStats PostStats PollStats AnalyticsSeriesQuery "
                       "AnalyticsBucket AnalyticsSeries AnalyticsPending AnalyticsFreshness "
                       "AnalyticsGranularity AnalyticsSeriesUnavailableReason".split(),
    "payment_types": "PaymentOrigin PaymentEnvironment PaymentAmount Invoice StorePurchaseIntent PaymentState "
                     "Payment RefundState Refund PremiumSourceState PremiumBillingSource MyEntitlements".split(),
    "boost_types": ["BoostSlot", "MyBoosts"],
    "payments": ["PremiumCheckoutRequest", "StorePurchasePending", "StorePurchaseResult", "StorePurchaseNotCompleted"],
    "bots": ["BotRuntimeSession", *(name + suffix for name, _ in DIRECT_BOT_METHOD_ADDITIONS["BotsService"]
                                   for suffix in ("Request", "Response"))],
    Path(DIRECT_MESSAGE_RECOVERY_FILE).stem: [
        "DirectMessageRecoveryEntry", "DirectMessageRecoveryAdvance",
        "DirectMessageRecoveryBaseline", "DirectMessageRecoveryBaselineReason",
    ],
}
for service, methods in NEW_SERVICE_METHODS.items():
    names = NEW_DECLARATIONS.setdefault(service.removesuffix("Service").lower(), [])
    names.append(service)
    names.extend(method + suffix for method in methods for suffix in ("Request", "Response"))
NEW_OWNERS = {"tinkle.v1." + name: f"tinkle/v1/{owner}.proto"
              for owner, names in NEW_DECLARATIONS.items() for name in names}
NEW_OWNERS.update({"tinkle.v1." + name: path for name, path in CASE_FILES.items()
                   if path in ("tinkle/v1/payment_updates.proto", "tinkle/v1/boost_updates.proto")})
CHANGED_DECLARATIONS.difference_update(NEW_OWNERS)

# New call declarations may be absent on origin/main; don't exclude whole files
# or stop comparing these declarations once main contains them.
CALL_ADDITIONS = {"tinkle.v1." + method + suffix
                 for method in CALL_METHODS for suffix in ("Request", "Response")}
CALL_ADDITIONS.update("tinkle.v1." + name for name in (
    "CallsService", "CallSession", "CallConnection", "CallConnection.IceServer", "CallSignal",
    "CallSignalPayload", "CallSignalPayload.IceTarget", "CallSignalPayload.Candidate",
    "CallChanged", "CallSignalsAvailable", "CallConnectionRefreshRequired",
    "Call", "CallRinging", "CallConnecting", "CallActive", "CallEnded", "CallEndReason",
    "CallMediaKind", "CallProfile", "CallMediaState", "CallConnectionState",
    "GroupCall", "GroupCallSettings", "GroupCallParticipant", "GroupCallParticipantRole",
    "GroupCallParticipantRestrictions", "GroupCallMediaState", "GroupCallInvitation", "GroupCallInvitationState",
    "GroupCallSession", "GroupCallConnection", "GroupCallTrack", "GroupCallTrack.Source",
    "CallHistoryEntry", "CallReference", "CallHistoryDirection", "CallMessageSummary", "CallDiagnostics",
    "CallPresentation", "CallPresentationEndpoint",
))
CALL_ADDITIONS.update("tinkle.v1." + name for name, path in CASE_FILES.items() if path == "tinkle/v1/call_updates.proto")
CHANGED_DECLARATIONS.difference_update(CALL_ADDITIONS)
# main may have the original 16 methods. The contract suite checks the entire
# service against the ordered calls inventory, including its unchanged prefix.
CHANGED_DECLARATIONS.add("tinkle.v1.CallsService")

# Exact option/collection additions are pinned by test_messaging_options_schema.py.
CHANGED_DECLARATIONS.update({"tinkle.v1." + name for name in (
    "CreateChatRequest", "AddChatParticipantRequest", "ReactionEffect",
    "GetRecentReactionsRequest", "GetRecentReactionsResponse",
    "ScheduleState", "ScheduledMessage", "GetScheduledMessagesRequest", "GetScheduledMessagesResponse",
    "CancelScheduledMessagesRequest", "CancelScheduledMessagesResponse", "ClosePollRequest", "ClosePollResponse",
)})

# Room-query declarations are pinned by test_messaging_media_schema.py.
CHANGED_DECLARATIONS.update({"tinkle.v1." + name for name in (
    "RoomQueryTarget", "GetRoomMembersRequest", "GetRoomMembersResponse",
    "GetRoomOnlineCountRequest", "GetRoomOnlineCountResponse", "RoomOnlineCountSample",
)})
# Domain pending additions are pinned, including baseline field preservation, by
# test_async_media_schema.py. Do not exempt unrelated declarations in these files.
CHANGED_DECLARATIONS.update({"tinkle.v1." + name for name in (
    "SendMediaResponse", "EditChatPhotoResponse", "EditPhotoResponse", "ChannelsService",
    "SendStatus", "SendReceipt", "SendState", "SendFailure", "SendStatusChanged",
    "ChatPhotoRepresentationChanged", "ProfilePhotoRepresentationChanged", "StickerAssetRepresentationChanged",
)})
CHANGED_DECLARATIONS.update({"tinkle.v1." + family + suffix
    for family in ("ChatPhotoUpdate", "ChannelPhotoUpdate", "ProfilePhotoUpdate", "AssetChange")
    for suffix in ("", "State", "Failure", "Changed")})
CHANGED_DECLARATIONS.update({"tinkle.v1." + method + suffix
    for method in ("GetSendStatus", "CancelSend", "GetChatPhotoUpdate", "CancelChatPhotoUpdate",
                   "GetPhotoUpdate", "CancelPhotoUpdate", "GetProfilePhotoUpdate", "CancelProfilePhotoUpdate",
                   "GetAssetChange", "CancelAssetChange")
    for suffix in ("Request", "Response")})

# Message type names rebinded by the *Source renames; a baseline field's
# typeName is mapped through this table before comparison so renames do not
# mask field-level drift.
RENAMED_TYPE_NAMES = {
    ".tinkle.v1.MessageTextEntity": ".tinkle.v1.Entity",
    ".tinkle.v1.MessageEntity": ".tinkle.v1.Entity",
    ".tinkle.v1.MediaInput": ".tinkle.v1.MediaSource",
    ".tinkle.v1.InputPhoto": ".tinkle.v1.PhotoSource",
    ".tinkle.v1.InputDocument": ".tinkle.v1.DocumentSource",
    ".tinkle.v1.InputGeoPoint": ".tinkle.v1.GeoPointSource",
    ".tinkle.v1.InputMessageContact": ".tinkle.v1.ContactSource",
    ".tinkle.v1.InputPoll": ".tinkle.v1.PollSource",
    ".tinkle.v1.PhotoInput": ".tinkle.v1.ChatPhotoSource",
    ".tinkle.v1.SingleMediaInput": ".tinkle.v1.SingleMediaSource",
    ".tinkle.v1.InputMedia": ".tinkle.v1.BotMediaSource",
}
REPLACED_FILES = {"tinkle/v1/realtime.proto"}


def declarations(image):
    """Index owned descriptors, including nested types and map entries."""
    result = {"message": {}, "enum": {}, "service": {}}

    def messages(items, prefix, filename):
        for item in items:
            name = prefix + item["name"]
            result["message"][name] = (filename, item)
            for enum in item.get("enumType", []):
                result["enum"][name + "." + enum["name"]] = (filename, enum)
            messages(item.get("nestedType", []), name + ".", filename)

    for file in image["file"]:
        if not file["name"].startswith("tinkle/"):
            continue
        prefix = file["package"] + "."
        messages(file.get("messageType", []), prefix, file["name"])
        for kind, key in (("enum", "enumType"), ("service", "service")):
            for item in file.get(key, []):
                result[kind][prefix + item["name"]] = (file["name"], item)
    return result


class SchemaBaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        images = {}
        for label, source in (("current", "."), ("baseline", ".git#branch=origin/main")):
            result = run_buf(
                "build", source, "--exclude-source-info",
                "--as-file-descriptor-set", "-o", "-#format=json",
            )
            images[label] = json.loads(result.stdout)
        cls.current = declarations(images["current"])
        cls.baseline = declarations(images["baseline"])

    def test_unrelated_contracts_are_unchanged(self):
        for kind in self.baseline:
            additions = CALL_ADDITIONS.copy()
            additions.update(n for n, (path, _) in self.current[kind].items() if NEW_OWNERS.get(n) == path)
            if kind in ("message", "enum"):
                additions.update(n for n, (path, _) in self.current[kind].items() if path in SOCIAL_FILES)
            elif kind == "service":
                additions.add("tinkle.v1.SocialService")
            baseline = {n: (current_filename(d[0], n), reset_descriptor_numbers(d[1]))
                        for n, d in self.baseline[kind].items()
                        if d[0] not in REPLACED_FILES | CHANGED_FILES
                         and n not in CHANGED_DECLARATIONS | RETIRED_PRESENCE_TYPES}
            if kind == "service":
                baseline = {n: (path, with_current_service_methods(service))
                            for n, (path, service) in baseline.items()}
            elif kind == "message":
                baseline = {n: (path, with_user_presence(n, descriptor))
                            for n, (path, descriptor) in baseline.items()}
            current = {n: d for n, d in self.current[kind].items()
                       if d[0] not in CHANGED_FILES and n not in CHANGED_DECLARATIONS
                       and (n not in additions or n in self.baseline[kind])}
            self.assertTrue(baseline)
            self.assertEqual(baseline, current, kind)

    def test_excluded_messages_keep_their_baseline_fields(self):
        """Keep baseline field contracts except pinned retirements and tag reset.

        The name exclusion above disables whole-message comparison; this
        closes the gap: each baseline field of an excluded message that
        exists in both images must still appear unchanged (type, mapped
        typeName, label, presence). Compact tags are checked globally;
        renamed-away and branch-introduced names are skipped.
        Message scope: excluded enums and services are untouched here.
        """
        for name in sorted(CHANGED_DECLARATIONS):
            if (name not in self.baseline["message"]
                    or name not in self.current["message"]):
                continue
            current_fields = {
                f["name"]: f
                for f in self.current["message"][name][1].get("field", [])
            }
            for field in self.baseline["message"][name][1].get("field", []):
                if name == "tinkle.v1.Update" and field["name"] == RETIRED_CONNECTIVITY_NAME:
                    continue
                short_name = name.removeprefix("tinkle.v1.")
                if short_name in THUMBNAILS and (field["name"], field["number"]) == (
                        "variants", THUMBNAILS[short_name][0]):
                    continue
                if short_name == "StickerView" and (field["name"], field["number"]) == ("thumb_file_id", 3):
                    continue
                field_name = FIELD_NAMES.get(field["name"], field["name"])
                # The custom-emoji rename preserves Reaction's tag and wire type.
                if name == "tinkle.v1.Reaction" and field_name == "document_id":
                    field_name = "custom_emoji_id"
                if field_name not in current_fields:
                    self.fail(f"{name}.{field_name} field was removed")
                current = current_fields[field_name]
                label = f"{name}.{field_name}"
                if field["name"] == "pm_oneside":
                    self.assertEqual("TYPE_ENUM", current["type"], label)
                    self.assertEqual(".tinkle.v1.PinScope", current["typeName"], label)
                else:
                    self.assertEqual(field["type"], current["type"], label)
                if field["name"] != "pm_oneside":
                    self.assertEqual(
                        RENAMED_TYPE_NAMES.get(field.get("typeName", ""),
                                               field.get("typeName", "")),
                        current.get("typeName", ""), label,
                    )
                self.assertEqual(field["label"], current["label"], label)
                expected_presence = field.get("proto3Optional", False) or (
                    name == "tinkle.v1.Dialog" and field_name == "read_outbox_max_id")
                self.assertEqual(expected_presence,
                                  current.get("proto3Optional", False), label)


if __name__ == "__main__":
    unittest.main()
