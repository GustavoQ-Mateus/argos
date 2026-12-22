from dataclasses import dataclass

PRICE_DATE = "2026-12-19"
MACHINE_TYPE = "g6.2xlarge"
MACHINE_USD_PER_HOUR = 0.9776
VOLUME_USD_PER_GB_MONTH = 0.08
PUBLIC_ADDRESS_USD_PER_HOUR = 0.005
HOURS_PER_MONTH = 730
VOLUME_GB = 150
PRICE_SOURCES = (
    "https://aws.amazon.com/ec2/pricing/on-demand/",
    "https://aws.amazon.com/ebs/pricing/",
    "https://aws.amazon.com/vpc/pricing/",
)


@dataclass(frozen=True, slots=True)
class Estimate:
    hours: float
    hourly_usd: float
    total_usd: float


def estimate(hours: float, volume_gb: int = VOLUME_GB) -> Estimate:
    volume_per_hour = volume_gb * VOLUME_USD_PER_GB_MONTH / HOURS_PER_MONTH
    hourly = MACHINE_USD_PER_HOUR + PUBLIC_ADDRESS_USD_PER_HOUR + volume_per_hour
    return Estimate(hours, hourly, hourly * hours)
