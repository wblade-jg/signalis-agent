"""API metrics collector via IPC.

This module collects HTTP metrics from instrumented applications via
Unix Domain Socket Inter-Process Communication.
"""

import os
import threading
from collector import register_collector
import asyncio
import pickle


@register_collector
class ApiCollector:
    """Collects HTTP metrics from applications via Unix socket IPC.
    
    Runs an async Unix socket server that receives pickled metric payloads
    from instrumented applications (e.g., FastAPI apps using the synapsis SDK).
    Supports both counters (requests by status code) and histograms (latency buckets).
    
    The IPC server runs in a separate thread to avoid blocking the main
    collection loop.
    
    Metrics received:
        - http_requests_total: Counter of HTTP requests by status code
        - http_request_duration_seconds: Histogram of request latencies
    """
    
    def __init__(self):
        """Initialize the collector and start the IPC server thread."""
        self._stats = {}
        self._source_label = "handler"
        self._histogram_label = {
            "http_requests_total": "status",
            "http_request_duration_seconds": "le",
        }
        threading.Thread(target=asyncio.run, args=(self.start_ipc_server(),)).start()

    def collect(self):
        """Collect current HTTP metrics from all connected sources.
        
        Returns:
            list: List of metric dictionaries for all received HTTP metrics.
        """
        metrics = []
        for source, stats in dict(self._stats).items():
            for name, value in stats.items():
                metrics.extend(self._decompose(source, name, value))
        return metrics

    def _decompose(self, source, name, value):
        """Decompose a metric value into individual labeled metrics.
        
        Handles both simple counter values and histogram/counter dictionaries.
        For histograms, each bucket becomes a separate metric with a label.
        
        Args:
            source: The source identifier (e.g., handler name)
            name: The metric name
            value: Either a number (simple counter) or dict (histogram/multi-counter)
        
        Returns:
            list: List of metric dictionaries, one per bucket/label combination.
        """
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
        """Handle incoming IPC client connections.
        
        Receives pickled metric payloads from connected clients and updates
        the internal stats dictionary. Each payload should contain a 'source'
        identifier and a 'metrics' dictionary.
        
        Args:
            reader: Async stream reader for receiving data
            writer: Async stream writer (for closing connection)
        """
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
        """Start the Unix socket IPC server.
        
        Creates a Unix domain socket at /tmp/uds_socket.sock and listens
        for incoming connections from instrumented applications. Runs
        indefinitely in a separate thread.
        """
        socket_path = "/tmp/uds_socket.sock"
        if os.path.exists(socket_path):
            os.remove(socket_path)

        server = await asyncio.start_unix_server(self.handle_client, path=socket_path)
        print(f"Servidor ipc escuchando en : {socket_path}")
        async with server:
            await server.serve_forever()
