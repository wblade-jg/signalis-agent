from generated import metrics_pb2

collectors_registered = []

global_labels = {}


def register_collector(collector):
    collectors_registered.append(collector())


def wrap_metric(metric):
    wrapper = metrics_pb2.Metric()
    wrapper.name = metric["name"]
    wrapper.value = metric["value"]
    wrapper.labels.update(metric["labels"])
    if global_labels:
        wrapper.labels.update(global_labels)
    return wrapper


def add_global_labels(labels):
    global_labels.update(labels)


def format_metric(metric):
    labels = ",".join(f'{k}="{v}"' for k, v in sorted(metric.labels.items()))
    suffix = f"{{{labels}}}" if metric.labels else ""
    return f"{metric.name}{suffix} {metric.value:g}"
