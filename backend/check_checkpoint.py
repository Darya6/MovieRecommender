
import torch
from pathlib import Path

checkpoint_path = (
    Path(__file__).parent
    / "artifacts"
    / "sasrec_backend"
    / "sasrec_checkpoint.pt"
)

checkpoint = torch.load(
    checkpoint_path,
    map_location="cpu",
    weights_only=False
)

print("Checkpoint keys:")
print(list(checkpoint.keys()))

print("\nModel config:")
print(checkpoint["config"])

print("\nNumber of items:", checkpoint["num_items"])
print("Number of users:", len(checkpoint["user_sequences"]))
