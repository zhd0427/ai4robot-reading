"""Retrieve public PDFs for an explicit Zotero import."""
from contextlib import closing
from http.client import HTTPSConnection, HTTPException
import ipaddress
import socket
import ssl
import time
from urllib.parse import quote, urljoin, urlsplit

MAX_BYTES = 25 * 1024 * 1024
REDIRECTS = {301,302,303,307,308}

class PDFUnavailable(RuntimeError):
    pass

def validate(data):
    if not data or len(data) > MAX_BYTES:
        raise PDFUnavailable("PDF 为空或超过 25 MiB")
    if not data.startswith(b"%PDF-"):
        raise PDFUnavailable("来源返回的不是 PDF 文件，可能需要在浏览器里登录或打开原文")
    return data

def _public_url(value):
    try:
        url = urlsplit(value)
        if (url.scheme != "https" or not url.hostname or url.port not in (None,443)
                or url.username or url.password or any(c.isspace() for c in value)):
            raise ValueError
        return url
    except (TypeError,ValueError):
        raise PDFUnavailable("PDF 下载仅支持公开的 HTTPS 文件地址") from None

def _public_addresses(host):
    endpoints = socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    if not endpoints:
        raise PDFUnavailable("PDF 来源没有可用网络地址")
    for *_, address in endpoints:
        ip = ipaddress.ip_address(address[0])
        if isinstance(ip,ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global or ip.is_multicast:
            raise PDFUnavailable("PDF 地址指向非公开网络")
    return endpoints

class _PublicConnection(HTTPSConnection):
    def connect(self):
        # Connect only to the addresses already checked above; do not resolve a second time.
        for family,socktype,proto,_,address in _public_addresses(self.host):
            raw = socket.socket(family,socktype,proto)
            try:
                raw.settimeout(self.timeout)
                raw.connect(address)
                self.sock = self._context.wrap_socket(raw,server_hostname=self.host)
                return
            except ssl.SSLError:
                raw.close()
                raise
            except OSError:
                raw.close()
        raise OSError("No public address could be reached")

def download(url):
    if not url:
        raise PDFUnavailable("来源未提供可直接下载的 PDF")
    deadline = time.monotonic()+35
    try:
        for _ in range(5):
            destination = _public_url(url)
            hostname = destination.hostname.encode("idna").decode("ascii")
            path = quote(destination.path or "/",safe="/%:@!$&'()*+,;=-._~")
            if destination.query:
                path += "?"+quote(destination.query,safe="%/:?@!$&'()*+,;=-._~[]")
            timeout = min(8,max(1,deadline-time.monotonic()))
            with closing(_PublicConnection(hostname,443,timeout=timeout,context=ssl.create_default_context())) as connection:
                connection.request("GET",path,headers={"Accept":"application/pdf,application/octet-stream",
                                                      "User-Agent":"AI4Robot/1.0"})
                with closing(connection.getresponse()) as response:
                    if time.monotonic() >= deadline:
                        raise PDFUnavailable("PDF 下载超时")
                    if response.status in REDIRECTS:
                        target = response.getheader("Location")
                        if not target:
                            raise PDFUnavailable("PDF 来源未提供有效的跳转地址")
                        url = urljoin(url,target)
                        continue
                    if response.status != 200:
                        raise PDFUnavailable(f"PDF 来源返回 HTTP {response.status}")
                    size = response.getheader("Content-Length","")
                    if size.isdigit() and int(size)>MAX_BYTES:
                        raise PDFUnavailable("PDF 超过 25 MiB")
                    chunks = bytearray()
                    while block := response.read1(min(65536,MAX_BYTES+1-len(chunks))):
                        chunks.extend(block)
                        if len(chunks)>MAX_BYTES:
                            raise PDFUnavailable("PDF 超过 25 MiB")
                        if time.monotonic() >= deadline:
                            raise PDFUnavailable("PDF 下载超时")
                    if size.isdigit() and int(size)!=len(chunks):
                        raise PDFUnavailable("PDF 下载不完整")
                    return validate(bytes(chunks))
    except (OSError,HTTPException,UnicodeError,ValueError):
        raise PDFUnavailable("无法从公开来源下载 PDF，请在浏览器里确认能否直接访问") from None
    raise PDFUnavailable("PDF 地址跳转次数过多")
