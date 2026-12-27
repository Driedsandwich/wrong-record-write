"""Sentry Agent Tracing by hand (Python SDK 3.x), plus a switch to write envelopes to a file."""
import json
import os

import sentry_sdk
from sentry_sdk.transport import Transport

AGENT = "Household Clerk"


class FileTransport(Transport):
    """Used when there is no DSN yet: keeps what would have been sent, for inspection."""
    path = None

    def capture_envelope(self, envelope):
        with open(self.path, "ab") as f:
            f.write(envelope.serialize() + b"\n")


def _strip(span, _hint=None):
    """SDK 3.1 puts the process command line (with local paths) on root spans. Keep it at home."""
    attributes = span.get("attributes") if isinstance(span, dict) else None
    if attributes:
        attributes.pop("process.command_args", None)
    return span


def init(release, environment, file=None):
    dsn = os.environ.get("SENTRY_DSN")
    extra = {}
    if not dsn:
        FileTransport.path = file or os.devnull
        dsn, extra = "https://0@o0.ingest.sentry.io/0", {"transport": FileTransport}
    sentry_sdk.init(dsn=dsn, traces_sample_rate=1.0, release=release, environment=environment,
                    server_name="local", default_integrations=False, before_send_span=_strip, **extra)


def start(op, name, parent=None, links=None, **attrs):
    attributes = {"sentry.op": f"gen_ai.{op}", "gen_ai.operation.name": op, "gen_ai.agent.name": AGENT}
    attributes.update({k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in attrs.items() if v is not None})
    kw = {"parent_span": parent} if parent is not None else {}
    return sentry_sdk.start_span(name=f"{op} {name}", attributes=attributes, active=False, links=links, **kw)


def put(span, **attrs):
    span.set_attributes({k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in attrs.items() if v is not None})
