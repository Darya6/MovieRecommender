# Старая архитектура (v2 проекта): сохранена, чтобы бэкенд открывал checkpoint прежнего формата.

import torch
import torch.nn as nn


class SASRecLegacyBlock(nn.Module):
    """
    Single-head causal self-attention block.
    Residual connections, LayerNorm and point-wise FFN.
    """

    def __init__(self, hidden_dim, dropout):
        super().__init__()

        self.hidden_dim = hidden_dim

        self.qkv = nn.Linear(hidden_dim, hidden_dim * 3)
        self.attention_output = nn.Linear(hidden_dim, hidden_dim)

        self.attention_dropout = nn.Dropout(dropout)
        self.output_dropout = nn.Dropout(dropout)

        self.norm1 = nn.LayerNorm(hidden_dim)
        self.norm2 = nn.LayerNorm(hidden_dim)

        self.ffn = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim * 4),
            nn.ReLU(),
            nn.Linear(hidden_dim * 4, hidden_dim),
            nn.Dropout(dropout)
        )

    def forward(self, x, valid_mask):
        batch_size, seq_len, hidden_dim = x.shape

        qkv = self.qkv(x)
        q, k, v = qkv.chunk(3, dim=-1)

        scores = torch.matmul(
            q, k.transpose(1, 2)
        ) / (hidden_dim ** 0.5)

        causal_mask = torch.triu(
            torch.ones(
                seq_len,
                seq_len,
                dtype=torch.bool,
                device=x.device
            ),
            diagonal=1
        )

        scores = scores.masked_fill(
            causal_mask.unsqueeze(0), -1e9
        )

        scores = scores.masked_fill(
            ~valid_mask.unsqueeze(1), -1e9
        )

        attention = torch.softmax(scores, dim=-1)
        attention = self.attention_dropout(attention)

        context = torch.matmul(attention, v)
        context = self.attention_output(context)

        x = self.norm1(
            x + self.output_dropout(context)
        )

        x = x * valid_mask.unsqueeze(-1)

        ff = self.ffn(x)
        x = self.norm2(x + ff)

        x = x * valid_mask.unsqueeze(-1)

        return x


class SASRecLegacyModel(nn.Module):
    """
    SASRec model used for MovieLens recommendation.
    """

    def __init__(
        self,
        num_items,
        max_len=50,
        hidden_dim=64,
        num_layers=2,
        dropout=0.2
    ):
        super().__init__()

        self.num_items = num_items
        self.max_len = max_len
        self.hidden_dim = hidden_dim

        self.item_embedding = nn.Embedding(
            num_items + 1,
            hidden_dim,
            padding_idx=0
        )

        self.position_embedding = nn.Embedding(
            max_len,
            hidden_dim
        )

        self.embedding_dropout = nn.Dropout(dropout)

        self.blocks = nn.ModuleList([
            SASRecLegacyBlock(
                hidden_dim=hidden_dim,
                dropout=dropout
            )
            for _ in range(num_layers)
        ])

        self.final_norm = nn.LayerNorm(hidden_dim)

        nn.init.normal_(
            self.item_embedding.weight,
            mean=0.0,
            std=0.02
        )

        nn.init.normal_(
            self.position_embedding.weight,
            mean=0.0,
            std=0.02
        )

        with torch.no_grad():
            self.item_embedding.weight[0].zero_()

    def forward(self, sequences):
        batch_size, seq_len = sequences.shape

        valid_mask = sequences.ne(0)

        positions = torch.arange(
            seq_len,
            device=sequences.device
        ).unsqueeze(0).expand(batch_size, -1)

        x = (
            self.item_embedding(sequences)
            * (self.hidden_dim ** 0.5)
        )

        x = x + self.position_embedding(positions)
        x = self.embedding_dropout(x)

        x = x * valid_mask.unsqueeze(-1)

        for block in self.blocks:
            x = block(x, valid_mask)

        x = self.final_norm(x)
        x = x * valid_mask.unsqueeze(-1)

        return x
