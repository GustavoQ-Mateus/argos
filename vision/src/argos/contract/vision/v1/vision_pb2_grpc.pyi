from collections.abc import Sequence
from typing import Protocol

import grpc

from argos.contract.vision.v1 import vision_pb2

class SearchCall(Protocol):
    def __call__(
        self,
        request: vision_pb2.SearchRequest,
        timeout: float | None = None,
        metadata: Sequence[tuple[str, str]] | None = None,
    ) -> vision_pb2.SearchResponse: ...

class VisionServiceStub:
    Search: SearchCall
    def __init__(self, channel: grpc.Channel) -> None: ...

class VisionServiceServicer:
    def Search(self, request: vision_pb2.SearchRequest, context: grpc.ServicerContext) -> vision_pb2.SearchResponse: ...

def add_VisionServiceServicer_to_server(servicer: VisionServiceServicer, server: grpc.Server) -> None: ...
