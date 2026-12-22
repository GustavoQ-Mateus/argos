FORBIDDEN_BUILD_FLAGS = ("--enable-gpl", "--enable-nonfree")
REQUIRED_ENCODER = "libvpx-vp9"


def check_build(version_text: str, encoders_text: str) -> list[str]:
    problems = [f"the build uses {flag}" for flag in FORBIDDEN_BUILD_FLAGS if flag in version_text]
    if REQUIRED_ENCODER not in encoders_text.split():
        problems.append(f"the build has no {REQUIRED_ENCODER} encoder")
    return problems
