class WSSubjects:
    USER_PREFIX = "ws.user."
    ROOM_PREFIX = "ws.room."
    BROADCAST = "ws.broadcast"
    PRESENCE_ONLINE = "ws.presence.online"
    PRESENCE_OFFLINE = "ws.presence.offline"
    ALL = "ws.>"

class WSStreams:
    STREAM_NAME = "WS_STREAM"
    SUBJECTS = [WSSubjects.ALL]
