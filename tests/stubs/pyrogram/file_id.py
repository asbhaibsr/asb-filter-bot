class FileId:
    @staticmethod
    def decode(s):
        f = FileId()
        f.dc_id, f.media_id, f.access_hash, f.file_reference = 4, int(s.split(":")[1]), 1, b"r"
        return f
