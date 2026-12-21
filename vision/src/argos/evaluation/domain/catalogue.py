from dataclasses import dataclass

from argos.vision import BodyStyle, Color, VehicleType

EXCLUDED_MODELS = ("vehicle.taxi.ford", "vehicle.ue4.audi.tt", "vehicle.ue4.mercedes.ccc")
PAINTS: dict[Color, tuple[int, int, int]] = {
    Color.WHITE: (235, 235, 235),
    Color.BLACK: (12, 12, 12),
    Color.GRAY: (125, 125, 125),
    Color.SILVER: (200, 205, 215),
    Color.RED: (170, 15, 15),
    Color.BLUE: (15, 45, 150),
    Color.GREEN: (20, 110, 40),
    Color.YELLOW: (230, 190, 10),
}


@dataclass(frozen=True, slots=True)
class VehicleModel:
    name: str
    vehicle_type: VehicleType
    body_style: BodyStyle | None
    paintable: bool = True
    large: bool = False


MODELS = (
    VehicleModel("vehicle.nissan.patrol", VehicleType.CAR, BodyStyle.SUV),
    VehicleModel("vehicle.kia.niro", VehicleType.CAR, BodyStyle.SUV),
    VehicleModel("vehicle.dodge.charger", VehicleType.CAR, BodyStyle.SEDAN),
    VehicleModel("vehicle.lincoln.mkz", VehicleType.CAR, BodyStyle.SEDAN),
    VehicleModel("vehicle.tesla.model3", VehicleType.CAR, BodyStyle.SEDAN),
    VehicleModel("vehicle.ue4.chevrolet.impala", VehicleType.CAR, BodyStyle.SEDAN),
    VehicleModel("vehicle.ue4.ford.crown", VehicleType.CAR, BodyStyle.SEDAN),
    VehicleModel("vehicle.ue4.ford.mustang", VehicleType.CAR, BodyStyle.COUPE),
    VehicleModel("vehicle.mini.cooper", VehicleType.CAR, BodyStyle.HATCHBACK),
    VehicleModel("vehicle.dodgecop.charger", VehicleType.CAR, BodyStyle.SEDAN, paintable=False),
    VehicleModel("vehicle.sprinter.mercedes", VehicleType.CAR, None, large=True),
    VehicleModel("vehicle.carlacola.actors", VehicleType.TRUCK, None, paintable=False, large=True),
    VehicleModel("vehicle.firetruck.actors", VehicleType.TRUCK, None, paintable=False, large=True),
    VehicleModel("vehicle.ambulance.ford", VehicleType.TRUCK, None, paintable=False, large=True),
    VehicleModel("vehicle.fuso.mitsubishi", VehicleType.BUS, None, large=True),
)


def model_named(name: str) -> VehicleModel:
    return next(model for model in MODELS if model.name == name)


def is_suv(name: str) -> bool:
    return model_named(name).body_style == BodyStyle.SUV
