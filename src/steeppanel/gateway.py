"""HTTP listener for collecting forms and sending the inventory result."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

from .workbench import open_room


def listen(database,host,port):
    with open_room(database) as room:
        class Listener(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.0'

            def reply(self,status,result):
                data = json.dumps(result,ensure_ascii=False,separators=(',',':')).encode()
                self.send_response(status)
                self.send_header('Content-Type','application/json; charset=utf-8')
                self.send_header('Content-Length',str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                route = urlsplit(self.path).path
                if route not in ('/healthz','/routes'):
                    self.reply(405,dict(problem='send the operation as POST'))
                    return
                self.reply(200,room(route))

            def do_POST(self):
                try:
                    length = int(self.headers.get('Content-Length','0'))
                    if not 1<=length<=4194304:
                        raise ValueError('body is empty or exceeds 4 MiB')
                    payload = json.loads(self.rfile.read(length))
                    result = room(urlsplit(self.path).path,payload)
                except LookupError as exc:
                    self.reply(404,dict(problem=str(exc)))
                except (ValueError,RecursionError) as exc:
                    self.reply(400,dict(problem=str(exc)))
                else:
                    self.reply(200,result)

        with HTTPServer((host,port),Listener) as server:
            server.serve_forever()
