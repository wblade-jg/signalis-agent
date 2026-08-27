import os
import threading
from collector import register_collector
import asyncio
import pickle


@register_collector
class ApiCollector:
    def __init__(self):
        self._stats = {}
        self._source_label = "handler"
        self._histogram_label = {
            "http_requests_total": "status",
            "http_request_duration_seconds": "le",
        }
        threading.Thread(target=asyncio.run, args=(self.start_ipc_server(),)).start()

    def collect(self):
        metrics = []
        for source, stats in dict(self._stats).items():
            for name, value in stats.items():
                metrics.extend(self._decompose(source, name, value))
        return metrics

    def _decompose(self, source, name, value):
        metrics = []
        labels = {self._source_label: source}
        if isinstance(value, dict):
            label = self._histogram_label.get(name, "bucket")
            for key, count in value.items():
                bucket_label = "+Inf" if key == float("inf") else str(key)
                metrics.append(
                    {"name": name, "value": count, "labels": {**labels, label: bucket_label}}
                )
            return metrics
        return [{"name": name, "value": value, "labels": labels}]

    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            while True:
                datos = await reader.read(1024)
                if not datos:
                    break
                payload = pickle.loads(datos)
                source = payload.get("source", "unknown")
                self._stats[source] = payload.get("metrics", {})
        except Exception as e:
            print(f"Error en el cliente: {e}")
        finally:
            writer.close()
            await writer.wait_closed()

    async def start_ipc_server(self):
        socket_path = "/tmp/uds_socket.sock"
        if os.path.exists(socket_path):
            os.remove(socket_path)

        server = await asyncio.start_unix_server(self.handle_client, path=socket_path)
        print(f"Servidor ipc escuchando en : {socket_path}")
        async with server:
            await server.serve_forever()
