"""Search request payloads for the two supported channels.

WhatsApp messages arrive as webhooks from the integration gateway (Evolution
API) while the online chat payload comes from the website widget. Both are
validated at the API boundary before any search is performed.
"""

from typing import Annotated, Final

from pydantic import BaseModel, ConfigDict, Field, IPvAnyAddress, SecretStr

MESSAGES_UPSERT_EVENT: Final[str] = "messages.upsert"
PERSONAL_JID_SUFFIX: Final[str] = "@s.whatsapp.net"
LID_JID_SUFFIX: Final[str] = "@lid"
GROUP_JID_SUFFIX: Final[str] = "@g.us"


class WhatsAppMessageKey(BaseModel):
    """Identification of a WhatsApp message and of its sender."""

    model_config = ConfigDict(populate_by_name=True)

    remote_jid: Annotated[str, Field(alias="remoteJid", min_length=1)]
    remote_jid_alt: Annotated[str | None, Field(alias="remoteJidAlt")] = None
    from_me: Annotated[bool, Field(alias="fromMe")]
    id: str = Field(min_length=1)


class WhatsAppExtendedText(BaseModel):
    """Text message with extra context (reply, link preview, WhatsApp Web)."""

    text: str | None = None


class WhatsAppMessageContent(BaseModel):
    """Content of a WhatsApp message; only text is supported."""

    model_config = ConfigDict(populate_by_name=True)

    conversation: str | None = None
    extended_text_message: Annotated[
        WhatsAppExtendedText | None, Field(alias="extendedTextMessage")
    ] = None

    @property
    def text(self) -> str | None:
        """Text from whichever field WhatsApp used, plain text first."""
        if self.conversation:
            return self.conversation
        if self.extended_text_message:
            return self.extended_text_message.text
        return None


class WhatsAppWebhookData(BaseModel):
    """The ``data`` section of an Evolution API webhook."""

    key: WhatsAppMessageKey
    message: WhatsAppMessageContent | None = None


class WhatsAppSearchPayload(BaseModel):
    """Webhook sent by the Evolution API when a WhatsApp message arrives.

    Only the fields used by the flow are modelled; any extra field of the
    webhook is ignored.
    """

    event: str
    instance: str = Field(min_length=1)
    apikey: SecretStr
    data: WhatsAppWebhookData

    @property
    def text(self) -> str | None:
        """Message text without surrounding spaces, or ``None`` when empty."""
        message = self.data.message
        raw_text = message.text if message else None
        stripped = raw_text.strip() if raw_text else ""
        return stripped or None

    @property
    def number(self) -> str:
        """Sender number without the JID suffix (LID senders use the alt JID)."""
        key = self.data.key
        jid = key.remote_jid
        if jid.endswith(LID_JID_SUFFIX) and key.remote_jid_alt:
            jid = key.remote_jid_alt
        return jid.removesuffix(PERSONAL_JID_SUFFIX)

    @property
    def message_id(self) -> str:
        """Identifier of the received message."""
        return self.data.key.id

    @property
    def is_group(self) -> bool:
        """Whether the message was sent in a group chat."""
        return self.data.key.remote_jid.endswith(GROUP_JID_SUFFIX)

    @property
    def should_process(self) -> bool:
        """Whether the webhook is a new text message from a person to answer."""
        return (
            self.event == MESSAGES_UPSERT_EVENT
            and not self.data.key.from_me
            and not self.is_group
            and self.text is not None
        )


class OnlineChatSearchPayload(BaseModel):
    """Message received from the online chat widget."""

    message: str = Field(min_length=1)
    user_code: str = Field(min_length=1)
    #user_ip: IPvAnyAddress
