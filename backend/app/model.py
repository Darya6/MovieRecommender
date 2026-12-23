"""
Модель SASRec, приближённая к оригинальной реализации (Kang & McAuley, 2018).
Код идентичен классам в ноутбуке (раздел 11): состояние обученной модели
из ноутбука загружается без преобразований.
"""
import torch
import torch.nn as nn


class SASRecOriginalBlock(nn.Module):
    """
    Блок SASRec по оригинальной реализации (Kang & McAuley, 2018):

    * LayerNorm применяется только к запросу (Q), ключи и значения берутся из входа блока;
    * масштабирование scores на sqrt(размера головы), маскирование будущего и padding-ключей;
    * остаточная связь внутри внимания идёт от нормализованного запроса;
    * point-wise FFN: две линейные размерности d -> d с ReLU и dropout, остаточная связь
      от нормализованного входа FFN;
    * после блока обнуляются позиции padding.
    """

    def __init__(self, hidden_dim, num_heads, dropout):
        super().__init__()
        if hidden_dim % num_heads != 0:
            raise ValueError("hidden_dim должен делиться на num_heads.")

        self.hidden_dim = hidden_dim
        self.num_heads = num_heads
        self.head_dim = hidden_dim // num_heads

        self.attn_norm = nn.LayerNorm(hidden_dim, eps=1e-8)
        self.query = nn.Linear(hidden_dim, hidden_dim)
        self.key = nn.Linear(hidden_dim, hidden_dim)
        self.value = nn.Linear(hidden_dim, hidden_dim)
        self.attn_dropout = nn.Dropout(dropout)

        self.ffn_norm = nn.LayerNorm(hidden_dim, eps=1e-8)
        self.ffn_in = nn.Linear(hidden_dim, hidden_dim)
        self.ffn_out = nn.Linear(hidden_dim, hidden_dim)
        self.ffn_dropout_1 = nn.Dropout(dropout)
        self.ffn_dropout_2 = nn.Dropout(dropout)

    def _split(self, x):
        batch, length, _ = x.shape
        return x.view(batch, length, self.num_heads, self.head_dim).transpose(1, 2)

    def forward(self, x, valid_mask):
        batch, length, _ = x.shape

        queries = self.attn_norm(x)
        q = self._split(self.query(queries))
        k = self._split(self.key(x))
        v = self._split(self.value(x))

        scores = torch.matmul(q, k.transpose(-1, -2)) / (self.head_dim ** 0.5)

        causal = torch.triu(
            torch.ones(length, length, dtype=torch.bool, device=x.device), diagonal=1
        )
        scores = scores.masked_fill(causal.view(1, 1, length, length), -1e9)
        scores = scores.masked_fill(~valid_mask.view(batch, 1, 1, length), -1e9)

        weights = self.attn_dropout(torch.softmax(scores, dim=-1))
        context = torch.matmul(weights, v)
        context = context.transpose(1, 2).contiguous().view(batch, length, self.hidden_dim)

        x = queries + context

        h = self.ffn_norm(x)
        y = self.ffn_out(self.ffn_dropout_1(torch.relu(self.ffn_in(h))))
        x = h + self.ffn_dropout_2(y)

        return x * valid_mask.unsqueeze(-1)


class SASRecOriginalModel(nn.Module):
    """SASRec: общий item embedding для входа и выхода, обучаемые позиционные эмбеддинги."""

    def __init__(self, num_items, max_len=200, hidden_dim=50, num_layers=2,
                 dropout=0.2, num_heads=1):
        super().__init__()

        self.num_items = num_items
        self.max_len = max_len
        self.hidden_dim = hidden_dim

        self.item_embedding = nn.Embedding(num_items + 1, hidden_dim, padding_idx=0)
        self.position_embedding = nn.Embedding(max_len, hidden_dim)
        self.embedding_dropout = nn.Dropout(dropout)

        self.blocks = nn.ModuleList([
            SASRecOriginalBlock(hidden_dim, num_heads, dropout)
            for _ in range(num_layers)
        ])
        self.final_norm = nn.LayerNorm(hidden_dim, eps=1e-8)

        self._init_weights()

    def _init_weights(self):
        for name, param in self.named_parameters():
            if param.dim() > 1:
                nn.init.xavier_normal_(param)
            elif name.endswith("bias"):
                nn.init.zeros_(param)
        with torch.no_grad():
            self.item_embedding.weight[0].zero_()

    def forward(self, sequences):
        batch, length = sequences.shape
        valid_mask = sequences.ne(0)

        positions = torch.arange(length, device=sequences.device).unsqueeze(0).expand(batch, -1)

        x = self.item_embedding(sequences) * (self.hidden_dim ** 0.5)
        x = x + self.position_embedding(positions)
        x = self.embedding_dropout(x)
        x = x * valid_mask.unsqueeze(-1)

        for block in self.blocks:
            x = block(x, valid_mask)

        x = self.final_norm(x)
        return x * valid_mask.unsqueeze(-1)
