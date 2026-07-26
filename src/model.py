import torch
import torch.nn as nn
from .positional_encoding import PositionalEncoder

class TransformerEncoder(nn.Module):
    def __init__(self, n_aksi=10, n_jeda=22, n_kategori=52, n_harga=12,
        dim=128, n_head=4, n_layers=2, ff=256, dropout=0.1, maxlen=128):
        super().__init__()
        sub_dim = dim // 4
        self.emb_aksi = nn.Embedding(n_aksi, sub_dim, padding_idx=0)
        self.emb_jeda = nn.Embedding(n_jeda, sub_dim, padding_idx=0)
        self.emb_kategori = nn.Embedding(n_kategori, sub_dim, padding_idx=0)
        self.emb_harga = nn.Embedding(n_harga, sub_dim, padding_idx=0)
        self.pos_encoder = PositionalEncoder(maxlen=maxlen, dim=dim)

        layer = nn.TransformerEncoderLayer(
            d_model=dim, nhead=n_head, dim_feedforward=ff,
            dropout=dropout, batch_first=True,
        )
        self.encoder = nn.TransformerEncoder(layer, num_layers=n_layers)

    def forward(self, aksi, jeda, kategori, harga, return_attention: bool = False):
        pad_mask = (aksi == 0)
        # Panjang asli tiap sesi (jumlah token non-padding) — dipakai untuk memotong bobot
        panjang_asli = int((~pad_mask[0]).sum().item())  # batch size=1 saat inferensi

        x = torch.cat([
            self.emb_aksi(aksi),
            self.emb_jeda(jeda),
            self.emb_kategori(kategori),
            self.emb_harga(harga),
        ], dim=-1)
        x = self.pos_encoder.encode(x)

        if not return_attention:
            x = self.encoder(x, src_key_padding_mask=pad_mask)
            return x, pad_mask

        # ── Ambil attention weights dari layer terakhir ──────────────────────
        # PyTorch fast-path menonaktifkan need_weights di hook, jadi kita
        # jalankan n-1 layer pertama lewat encoder, lalu layer terakhir secara
        # manual dengan need_weights=True agar attn_weight benar-benar dikembalikan.
        layers = self.encoder.layers
        n_layers = len(layers)

        # Jalankan semua layer kecuali yang terakhir
        for layer in layers[:-1]:
            x = layer(x, src_key_padding_mask=pad_mask)

        # Layer terakhir: panggil self_attn secara manual dengan need_weights=True
        last: nn.TransformerEncoderLayer = layers[-1]  # type: ignore[assignment]
        # Self-attention mengharapkan (seq, batch, dim) atau (batch, seq, dim)
        # tergantung batch_first; last.self_attn.batch_first = True
        x_norm = last.norm1(x)
        attn_out, attn_weights = last.self_attn(
            x_norm, x_norm, x_norm,
            key_padding_mask=pad_mask,
            need_weights=True,       # paksa kembalikan bobot
            average_attn_weights=True,  # rata-rata antar head (PyTorch >= 1.11)
        )
        # Residual + dropout (sesuai arsitektur pre-norm/post-norm)
        x = x + last.dropout1(attn_out)
        # Feedforward
        x2 = last.norm2(x)
        x2 = last.linear2(last.dropout(last.activation(last.linear1(x2))))
        x = x + last.dropout2(x2)

        # attn_weights: (batch, seq, seq) — ambil rata-rata bobot diterima tiap token
        # (kolom = seberapa banyak token itu "diperhatikan" oleh semua query)
        bobot_tensor = attn_weights[0].mean(dim=0)          # (seq,)
        bobot = bobot_tensor[:panjang_asli].detach().cpu().tolist()  # potong padding

        return x, pad_mask, bobot



class Classifier(nn.Module):
    def __init__(self, dim=128):
        super().__init__()
        self.linear = nn.Linear(dim, 1)

    def forward(self, x, pad_mask):
        mask = (~pad_mask).unsqueeze(-1).float()
        x_mean = (x * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-6)
        return self.linear(x_mean).squeeze(-1)


class DetectorModel(nn.Module):
    def __init__(self, **kwargs):
        super().__init__()
        dim = kwargs.get("dim", 128)
        self.encoder = TransformerEncoder(**kwargs)
        self.classifier = Classifier(dim=dim)

    def forward(self, aksi, jeda, kategori, harga, return_attention: bool = False):
        """
        Forward pass DetectorModel.

        Parameter
        ---------
        return_attention : bool, default False
            Jika False (default): mengembalikan logit skalar — perilaku lama tidak berubah.
            Jika True: mengembalikan tuple (logit, bobot_attention) di mana
            bobot_attention adalah list float sepanjang jumlah kejadian asli
            (tanpa padding), dirata-rata antar head dari self-attention layer terakhir.
        """
        if return_attention:
            x, pad_mask, bobot = self.encoder(aksi, jeda, kategori, harga, return_attention=True)
            logit = self.classifier(x, pad_mask)
            return logit, bobot
        x, pad_mask = self.encoder(aksi, jeda, kategori, harga)
        return self.classifier(x, pad_mask)