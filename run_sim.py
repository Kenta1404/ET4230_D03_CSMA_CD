import json
from src.aloha_sim import run_pure_aloha, run_slotted_aloha
from src.csma_cd_sim import run_csma_cd


def run_sim(config):
    protocol = config["protocol"]
    if protocol == "csma_cd":
        return run_csma_cd(config)
    elif protocol == "pure_aloha":
        return run_pure_aloha(config)
    elif protocol == "slotted_aloha":
        return run_slotted_aloha(config)
    else:
        raise ValueError(f"Unsupported protocol: {protocol}")


if __name__ == "__main__":
    with open("configs/config.json", "r", encoding="utf-8") as f:
        config = json.load(f)

    result = run_sim(config)

    print("Protocol:", config["protocol"])
    print("Generated:", result["generated"])
    print("Delivered:", sum(
        1 for frame in result["frames"]
        if frame["status"] == "delivered"
    ))
    print("Dropped:", sum(
        1 for frame in result["frames"]
        if frame["status"] == "dropped"
    ))
    print("Pending:", result["pending"])
    print("Collisions:", result["collisions"])