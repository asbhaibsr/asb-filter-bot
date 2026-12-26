class RPCError(Exception):
    value = None


class FloodWait(RPCError):
    def __init__(self, value=1):
        self.value = value


for _n in ("UserIsBlocked", "InputUserDeactivated", "PeerIdInvalid", "UserNotParticipant", "MessageNotModified", "FileReferenceExpired", "FileReferenceEmpty", "AccessTokenInvalid", "AccessTokenExpired"):
    globals()[_n] = type(_n, (RPCError,), {})
