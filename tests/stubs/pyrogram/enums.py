import enum


class ChatMemberStatus(enum.Enum):
    OWNER = 1
    ADMINISTRATOR = 2
    MEMBER = 3
    RESTRICTED = 4
    LEFT = 5
    BANNED = 6


class ChatType(enum.Enum):
    PRIVATE = 1
    GROUP = 2
    SUPERGROUP = 3
    CHANNEL = 4


class ParseMode(enum.Enum):
    HTML = 1


class MessageEntityType(enum.Enum):
    URL = 1
    TEXT_LINK = 2


class ChatMembersFilter(enum.Enum):
    ADMINISTRATORS = 1
