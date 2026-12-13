"""ДЗ 2, задача 1.
Функции потерь для двухбашенных моделей."""
from typing import Optional

import torch
import torch.nn.functional as F


def full_softmax_loss(user_emb: torch.Tensor, item_emb: torch.Tensor, pos_ids: torch.Tensor) -> torch.Tensor:
    """L = mean_u [ -r(u, i+) + log sum_j exp r(u, j) ]"""
    logits = user_emb @ item_emb.T  # [B, N]
    return F.cross_entropy(logits, pos_ids)


def bce_loss(user_emb: torch.Tensor, pos_emb: torch.Tensor, neg_emb: torch.Tensor) -> torch.Tensor:
    """L = mean_u [ -log sigma(r+) - sum_k log(1 - sigma(r_k-)) ]"""
    pos_logit = (user_emb * pos_emb).sum(-1)                    # [B]
    neg_logit = torch.einsum("bd,bkd->bk", user_emb, neg_emb)   # [B, K]
    loss = -F.logsigmoid(pos_logit) - F.logsigmoid(-neg_logit).sum(-1)
    return loss.mean()


def bpr_loss(user_emb: torch.Tensor, pos_emb: torch.Tensor, neg_emb: torch.Tensor) -> torch.Tensor:
    """L = mean_u mean_k [ -log sigma(r+ - r_k-) ]"""
    pos_logit = (user_emb * pos_emb).sum(-1)                    # [B]
    neg_logit = torch.einsum("bd,bkd->bk", user_emb, neg_emb)   # [B, K]
    return (-F.logsigmoid(pos_logit.unsqueeze(1) - neg_logit)).mean(-1).mean()


def sampled_softmax_uniform_loss(user_emb: torch.Tensor, pos_emb: torch.Tensor, pos_ids: torch.Tensor,
                                 neg_emb: torch.Tensor, neg_ids: torch.Tensor,
                                 negative_mask: Optional[torch.Tensor] = None) -> torch.Tensor:
    """Sampled softmax с общими негативами; accidental hits исключаются из знаменателя."""
    pos_logit = (user_emb * pos_emb).sum(-1)       # [B]
    neg_logit = user_emb @ neg_emb.T               # [B, K]
    valid = neg_ids.unsqueeze(0) != pos_ids.unsqueeze(1)  # [B, K]
    if negative_mask is not None:
        valid = valid & negative_mask.bool()
    neg_logit = neg_logit.masked_fill(~valid, float("-inf"))
    logits = torch.cat([pos_logit.unsqueeze(1), neg_logit], dim=1)  # [B, 1+K]
    return (torch.logsumexp(logits, dim=1) - pos_logit).mean()


def _in_batch_mask(pos_ids: torch.Tensor, negative_mask: Optional[torch.Tensor]) -> torch.Tensor:
    """[B, B] bool: можно ли брать позитив строки v негативом для пользователя u (диагональ — False)."""
    B = pos_ids.shape[0]
    mask = pos_ids.unsqueeze(0) != pos_ids.unsqueeze(1)  # pos_ids[v] != pos_ids[u]
    if negative_mask is not None:
        mask = mask & negative_mask.bool()
    eye = torch.eye(B, dtype=torch.bool, device=pos_ids.device)
    return mask & ~eye


def _in_batch_softmax_from_logits(logits: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    """logits [B, B] (скорректированные), mask — допустимые негативы. Позитив — диагональ."""
    B = logits.shape[0]
    eye = torch.eye(B, dtype=torch.bool, device=logits.device)
    masked = logits.masked_fill(~(mask | eye), float("-inf"))
    lse = torch.logsumexp(masked, dim=1)
    return (lse - logits.diagonal()).mean()


def in_batch_softmax_loss(user_emb: torch.Tensor, pos_emb: torch.Tensor, pos_ids: torch.Tensor,
                          negative_mask: Optional[torch.Tensor] = None) -> torch.Tensor:
    """In-batch sampled softmax."""
    logits = user_emb @ pos_emb.T
    mask = _in_batch_mask(pos_ids, negative_mask)
    return _in_batch_softmax_from_logits(logits, mask)


def in_batch_logq_loss(user_emb: torch.Tensor, pos_emb: torch.Tensor, pos_ids: torch.Tensor,
                       log_q: torch.Tensor, negative_mask: Optional[torch.Tensor] = None) -> torch.Tensor:
    """In-batch softmax со стандартной logQ-коррекцией: s(u, v) = r(u, p_v) - log q(p_v) для всех столбцов."""
    logits = user_emb @ pos_emb.T - log_q.unsqueeze(0)
    mask = _in_batch_mask(pos_ids, negative_mask)
    return _in_batch_softmax_from_logits(logits, mask)


def corrected_logq_loss(user_emb: torch.Tensor, pos_emb: torch.Tensor, pos_ids: torch.Tensor,
                        log_q: torch.Tensor, negative_mask: Optional[torch.Tensor] = None) -> torch.Tensor:
    """Исправленная logQ-коррекция.

    Позитив в знаменатель не входит, негативы корректируются на -log q,
    loss пользователя взвешивается на stop_gradient(1 - P_u).
    """
    logits = user_emb @ pos_emb.T                      # [B, B]
    pos_logit = logits.diagonal()                      # [B]
    mask = _in_batch_mask(pos_ids, negative_mask)      # [B, B]
    n = mask.sum(dim=1)                                # [B]
    has_neg = n > 0

    neg_logits = logits - log_q.unsqueeze(0)
    neg_logits = neg_logits.masked_fill(~mask, float("-inf"))
    # строки без негативов заменяются конечными нулями, чтобы не было nan в градиентах
    neg_logits = torch.where(has_neg.unsqueeze(1), neg_logits, torch.zeros_like(neg_logits))
    lse = torch.logsumexp(neg_logits, dim=1)           # [B]
    loss_u = lse - pos_logit

    with torch.no_grad():
        n_f = n.clamp(min=1).to(lse.dtype)
        # P_u = exp(r+) / (exp(r+) + exp(lse)/n_u) = sigmoid(r+ - lse + log n_u)
        P = torch.sigmoid(pos_logit - lse + torch.log(n_f))
        w = 1.0 - P

    weight = has_neg.to(loss_u.dtype)
    denom = weight.sum().clamp(min=1.0)
    return (w * loss_u * weight).sum() / denom
