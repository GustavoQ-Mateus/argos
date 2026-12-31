from concurrent.futures import ThreadPoolExecutor
from typing import override

import grpc
import pytest

from argos.contract.vision.v1 import vision_pb2, vision_pb2_grpc

INCIDENT_ID_KEY = "argos-incident-id"
INCIDENT_ID = "00000000-0000-4000-8000-000000000001"
TIMEOUT_SECONDS = 5


class FakeVision(vision_pb2_grpc.VisionServiceServicer):
    def __init__(self, response: vision_pb2.SearchResponse) -> None:
        self.response = response
        self.requests: list[vision_pb2.SearchRequest] = []
        self.incident_ids: list[str | bytes] = []

    @override
    def Search(self, request: vision_pb2.SearchRequest, context: grpc.ServicerContext) -> vision_pb2.SearchResponse:
        self.requests.append(request)
        self.incident_ids += [value for key, value in context.invocation_metadata() if key == INCIDENT_ID_KEY]
        return self.response


@pytest.mark.integration
def test_a_search_goes_to_the_service_and_comes_back_with_the_new_messages() -> None:
    query = vision_pb2.SearchQuery(
        description=vision_pb2.VehicleDescription(color=vision_pb2.COLOR_GRAY),
        camera_ids=["core01-cam01", "core01-cam02"],
        start_seconds=10,
        end_seconds=40,
    )
    request = vision_pb2.SearchRequest(query=query)
    response = vision_pb2.SearchResponse(
        result=vision_pb2.SearchResult(contract_version="argos.vision.v1", query=query),
        cameras_without_index=["core01-cam02"],
    )
    fake = FakeVision(response)
    server = grpc.server(ThreadPoolExecutor(max_workers=1))
    vision_pb2_grpc.add_VisionServiceServicer_to_server(fake, server)
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()

    try:
        with grpc.insecure_channel(f"127.0.0.1:{port}") as channel:
            answer = vision_pb2_grpc.VisionServiceStub(channel).Search(
                request, timeout=TIMEOUT_SECONDS, metadata=((INCIDENT_ID_KEY, INCIDENT_ID),)
            )
    finally:
        server.stop(grace=None).wait(TIMEOUT_SECONDS)

    assert fake.requests == [request]
    assert fake.incident_ids == [INCIDENT_ID]
    assert answer == response
