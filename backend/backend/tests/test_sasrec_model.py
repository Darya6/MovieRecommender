"""Тесты модели SASRec и загрузки checkpoint. Требуют torch."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")

from app.model import SASRecOriginalModel  # noqa: E402
from app.recommender import SASRecBaseRecommender  # noqa: E402


def make_model(num_items=30, max_len=12, hidden=16, layers=2, heads=2, seed=0):
    torch.manual_seed(seed)
    return SASRecOriginalModel(
        num_items=num_items, max_len=max_len, hidden_dim=hidden,
        num_layers=layers, dropout=0.0, num_heads=heads,
    ).eval()


def test_future_items_do_not_leak():
    model = make_model()
    a = torch.randint(1, 31, (3, 12))
    a[0, :4] = 0
    b = a.clone()
    b[:, 8:] = torch.randint(1, 31, (3, 4))
    out_a, out_b = model(a), model(b)
    assert torch.allclose(out_a[:, :8], out_b[:, :8], atol=1e-6)


def test_padding_positions_are_zero_and_finite():
    model = make_model()
    out = model(torch.zeros(2, 12, dtype=torch.long))
    assert torch.isfinite(out).all() and (out == 0).all()


def test_padding_embedding_is_zero():
    model = make_model()
    assert (model.item_embedding.weight[0] == 0).all()


def test_checkpoint_roundtrip_matches_direct_model(tmp_path):
    num_items, max_len = 30, 12
    model = make_model(num_items, max_len)
    config = {"max_len": max_len, "hidden_dim": 16, "num_layers": 2,
              "dropout": 0.0, "num_heads": 2}
    item2idx = {1000 + i: i + 1 for i in range(num_items)}
    sequences = {7: [3, 5, 9, 11]}
    path = tmp_path / "ckpt.pt"
    torch.save({
        "architecture": "sasrec_original_v2",
        "model_state_dict": model.state_dict(),
        "config": config, "item2idx": item2idx,
        "user_sequences": sequences,
        "popularity": {m: 1 for m in item2idx},
        "user_seen": {7: [1000 + i - 1 for i in sequences[7]]},
        "threshold": 4.0, "seed": 1, "num_items": num_items,
    }, path)

    base = SASRecBaseRecommender(path, device="cpu")
    assert base.architecture == "sasrec_original_v2" and base.seen_is_complete

    candidates = np.array([1000 + i for i in range(num_items) if i + 1 not in sequences[7]])
    got = base.score(7, candidates)

    x = torch.zeros(1, max_len, dtype=torch.long)
    x[0, -4:] = torch.tensor(sequences[7])
    with torch.no_grad():
        user_vec = model(x)[0, -1]
        idx = torch.tensor([item2idx[int(m)] for m in candidates])
        expected = (model.item_embedding(idx) @ user_vec).numpy()
    assert np.allclose(got, expected, atol=1e-5)


def test_legacy_checkpoint_still_loads(tmp_path):
    from app.model_legacy import SASRecLegacyModel

    torch.manual_seed(0)
    legacy = SASRecLegacyModel(num_items=20, max_len=10, hidden_dim=16, num_layers=1, dropout=0.1)
    item2idx = {100 + i: i + 1 for i in range(20)}
    path = tmp_path / "old.pt"
    torch.save({
        "model_state_dict": legacy.state_dict(),
        "config": {"max_len": 10, "hidden_dim": 16, "num_layers": 1, "dropout": 0.1},
        "item2idx": item2idx, "user_sequences": {1: [1, 2, 3]},
        "popularity": {m: 1 for m in item2idx}, "threshold": 4.0, "seed": 1, "num_items": 20,
    }, path)

    with pytest.warns(RuntimeWarning):
        base = SASRecBaseRecommender(path, device="cpu")
    assert base.architecture == "legacy" and not base.seen_is_complete
    scores = base.score(1, np.array(list(item2idx))[3:])
    assert scores.shape == (17,) and np.isfinite(scores).all()
