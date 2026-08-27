from collector import collectors_registered, add_global_labels, wrap_metric, format_metric
import cpu_collector
import memory_collector
import api_collector
import time
from generated import metrics_pb2, metrics_pb2_grpc
import grpc


def main():
    HOST = "localhost:50051"
    with grpc.insecure_channel(HOST) as channel:
        stub = metrics_pb2_grpc.ExporterServiceStub(channel)

        try:
            add_global_labels({"env": "development"})
            while True:
                time.sleep(5)
                snapshot = metrics_pb2.Snapshot()
                for collector in collectors_registered:
                    raw_metrics = collector.collect()
                    for raw_metric in raw_metrics:
                        metric = wrap_metric(raw_metric)
                        snapshot.metrics.append(metric)
                print("\n".join(format_metric(m) for m in snapshot.metrics))
                try:
                    response = stub.send_snapshot(snapshot)
                    print("Metricas enviadas correctamente")
                except grpc.RpcError as e:
                    print(f"Error en la llamada gRPC: {e}")
                
        except KeyboardInterrupt:
            print("Cerrando cliente")


if __name__ == "__main__":
    main()
