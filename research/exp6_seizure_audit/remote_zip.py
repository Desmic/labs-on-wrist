"""List a remote zip archive without downloading it (HTTP range requests on the central directory)."""
import io, sys, zipfile, json
import requests

class Remote(io.IOBase):
    def __init__(self, url):
        self.url, self.pos = url, 0
        self.s = requests.Session()
        r = self.s.get(url, headers={"Range": "bytes=0-0"}, timeout=120)
        self.size = int(r.headers["Content-Range"].split("/")[1])
        self.final = r.url
        self.cache = {}
    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos
    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else (self.pos + off if whence == 1 else self.size + off)
        return self.pos
    def read(self, n=-1):
        if n < 0: n = self.size - self.pos
        if n == 0 or self.pos >= self.size: return b""
        a, b = self.pos, min(self.size, self.pos + n) - 1
        # fetch generously near the end, where the directory lives
        lo = max(0, a - 0); hi = min(self.size - 1, max(b, a + 4 * 1024 * 1024 - 1))
        for (ca, cb), data in self.cache.items():
            if ca <= a and b <= cb:
                self.pos = b + 1; return data[a - ca:b - ca + 1]
        r = self.s.get(self.final, headers={"Range": f"bytes={lo}-{hi}"}, timeout=300)
        self.cache[(lo, hi)] = r.content
        self.pos = b + 1
        return r.content[a - lo:b - lo + 1]

if __name__ == "__main__":
    out = {}
    for url in sys.argv[2:]:
        z = zipfile.ZipFile(Remote(url))
        out[url.split("/files/")[1].split("/")[0]] = [(i.filename, i.file_size, i.compress_size) for i in z.infolist()]
        print(url.split("/files/")[1].split("/")[0], len(z.infolist()), flush=True)
    json.dump(out, open(sys.argv[1], "w"))
