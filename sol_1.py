import torch
import torch.nn.functional as F


def pinnersage_medoid(embeddings: torch.Tensor) -> torch.Tensor:
    # D_ij = ||x_i - x_j||_2
    diff = embeddings.unsqueeze(1) - embeddings.unsqueeze(0)  # [N, N, D]
    dist = torch.linalg.norm(diff, dim=-1)                    # [N, N]
    sums = dist.sum(dim=1)                                    # [N]
    idx = torch.argmin(sums)                                  # first min
    return embeddings[idx]


def pinnersage_cluster_importance(
    timestamps: torch.Tensor,
    cluster_ids: torch.Tensor,
    num_clusters: int,
    decay: float = 0.1,
) -> torch.Tensor:
    t_max = timestamps.max()
    w = torch.exp(-decay * (t_max - timestamps))
    importance = torch.zeros(
        num_clusters, dtype=timestamps.dtype, device=timestamps.device
    )
    importance.scatter_add_(0, cluster_ids, w)
    return importance


def dcn_cross_layer(
    x0: torch.Tensor,
    xl: torch.Tensor,
    w: torch.Tensor,
    bias: torch.Tensor,
) -> torch.Tensor:
    return x0 * (xl @ w).unsqueeze(-1) + bias + xl


def dcn_v2_cross_layer(
    x0: torch.Tensor,
    xl: torch.Tensor,
    u: torch.Tensor,
    v: torch.Tensor,
    bias: torch.Tensor,
) -> torch.Tensor:
    # x0 * ((xl @ v^T) @ u^T + bias) + xl
    return x0 * ((xl @ v.transpose(0, 1)) @ u.transpose(0, 1) + bias) + xl