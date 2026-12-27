"""
Karınca Yolu, İz Deseni ve Karşılaştırma Grafiği Görselleştirme Modülü.

Renk Sistemi:
    Saf Beyaz (#ffffff), Mat Antrasit Siyah (#1b1b1b) ve Tekil Turuncu Vurgu (#e85a2a).

Destek ve Kaynak Beyanı (TÜBİTAK Şeffaflık Bildirimi):
    Bu modül, yapay zeka asistanı (Google Antigravity / Gemini) desteğinden
    yararlanılarak geliştirilmiştir. Kullanılan açık kaynak kütüphaneler:
    Matplotlib (Agg arka ucu), NumPy.
"""

from __future__ import annotations

import io
import matplotlib

matplotlib.use("Agg")

import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np

from .ant_cipher import ANT_MATRIX, COLS, ROWS, CipherResult, display_char


def render_ant_trail_png(
    cipher_result: CipherResult,
    pheromone_grid: list[list[float]] | None = None,
) -> bytes:
    """6×8 matris üzerinde sade siyah-beyaz-turuncu karınca yolu görseli üretir."""
    fig, ax = plt.subplots(figsize=(10.2, 6.6), dpi=165)
    fig.patch.set_facecolor("#1b1b1b")
    ax.set_facecolor("#1b1b1b")

    visited_coords = set(cipher_result.path_coords)

    for r in range(ROWS):
        for c in range(COLS):
            is_vis = (r + 1, c + 1) in visited_coords
            rect = patches.Rectangle(
                (c + 0.04, ROWS - 1 - r + 0.04),
                0.92,
                0.92,
                facecolor="#252525" if is_vis else "#161616",
                edgecolor="#e85a2a" if is_vis else "#2c2c2c",
                linewidth=1.3 if is_vis else 0.8,
            )
            ax.add_patch(rect)

            ch_lbl = display_char(ANT_MATRIX[r][c])
            ax.text(
                c + 0.5,
                ROWS - 1 - r + 0.52,
                ch_lbl,
                ha="center",
                va="center",
                fontsize=13,
                fontweight="bold",
                color="#ffffff" if is_vis else "#bdbdbd",
            )
            ax.text(
                c + 0.12,
                ROWS - 1 - r + 0.14,
                f"{r + 1},{c + 1}",
                ha="left",
                va="bottom",
                fontsize=6.5,
                color="#777777",
            )

    coords = cipher_result.path_coords
    for idx in range(len(coords) - 1):
        r1, c1 = coords[idx]
        r2, c2 = coords[idx + 1]
        x1, y1 = c1 - 0.5, ROWS - r1 + 0.5
        x2, y2 = c2 - 0.5, ROWS - r2 + 0.5
        if (r1, c1) == (r2, c2):
            continue
        ax.annotate(
            "",
            xy=(x2, y2),
            xytext=(x1, y1),
            arrowprops=dict(
                arrowstyle="-|>,head_length=0.5,head_width=0.28",
                color="#ffffff",
                lw=1.5,
                alpha=0.78,
                shrinkA=18,
                shrinkB=18,
                connectionstyle="arc3,rad=0.12",
            ),
            zorder=4,
        )

    cell_steps: dict[tuple[int, int], list[int]] = {}
    for idx, coord in enumerate(coords):
        cell_steps.setdefault(coord, []).append(idx + 1)

    for (r, c), step_nums in cell_steps.items():
        x = c - 0.5
        y = ROWS - r + 0.5
        is_endpoint = (1 in step_nums) or (len(coords) in step_nums)
        badge_bg = "#e85a2a" if is_endpoint else "#ffffff"
        badge_fg = "#ffffff" if is_endpoint else "#181818"
        label = ",".join(str(n) for n in step_nums)
        ax.text(
            x + 0.30,
            y + 0.30,
            label,
            ha="center",
            va="center",
            fontsize=7.5,
            fontweight="bold",
            color=badge_fg,
            bbox=dict(boxstyle="square,pad=0.22", facecolor=badge_bg, edgecolor="none"),
            zorder=6,
        )

    ax.set_xlim(0, COLS)
    ax.set_ylim(0, ROWS)
    ax.set_aspect("equal")
    ax.axis("off")

    freq_note = f"  ·  {cipher_result.freq_hz:.2f} Hz" if cipher_result.freq_hz else ""
    ax.set_title(
        f"6×8 KARINCA YOLU{freq_note}",
        color="#ffffff",
        fontsize=12,
        fontweight="bold",
        pad=14,
    )
    fig.text(
        0.5,
        0.02,
        f"Şifreli Metin: {cipher_result.output_text}",
        ha="center",
        color="#a8a8a8",
        fontsize=9.5,
    )

    buf = io.BytesIO()
    plt.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


def render_secret_path_png(cipher_result: CipherResult) -> bytes:
    """Harfleri gizleyip yalnızca sade geometrik karınca iz desenini çizer."""
    fig, ax = plt.subplots(figsize=(8.0, 6.0), dpi=165)
    fig.patch.set_facecolor("#ffffff")
    ax.set_facecolor("#ffffff")

    coords = cipher_result.path_coords
    xs = [c - 0.5 for _, c in coords]
    ys = [ROWS - r + 0.5 for r, _ in coords]

    for x in range(COLS + 1):
        ax.axvline(x, color="#ececec", lw=0.8)
    for y in range(ROWS + 1):
        ax.axhline(y, color="#ececec", lw=0.8)

    ax.plot(xs, ys, color="#181818", lw=2.2, solid_capstyle="round", solid_joinstyle="round", zorder=3)
    if xs:
        ax.scatter(xs, ys, s=36, color="#181818", zorder=4)
        ax.scatter([xs[0], xs[-1]], [ys[0], ys[-1]], s=90, color="#e85a2a", zorder=5)

    ax.set_xlim(0, COLS)
    ax.set_ylim(0, ROWS)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(
        "KARINCA İZ DESENİ",
        color="#181818",
        fontsize=11.5,
        fontweight="bold",
        pad=12,
    )

    buf = io.BytesIO()
    plt.tight_layout()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


def render_security_comparison_png(report: dict) -> bytes:
    """Sezar ve Karınca-Frekans entropi karşılaştırmasını sade siyah/turuncu grafikle çizer."""
    models = report["models"]
    labels = [
        "Açık Metin",
        "Sezar",
        "Karınca 6×8",
        "Karınca + Frekans",
    ]
    entropies = [
        report["input_entropy"],
        models["caesar"]["entropy"],
        models["ant_classic"]["entropy"],
        models["ant_freq"]["entropy"],
    ]
    colors = ["#cfcfcd", "#8c8c8c", "#1b1b1b", "#e85a2a"]

    fig, ax = plt.subplots(figsize=(8.2, 4.0), dpi=155)
    fig.patch.set_facecolor("#ffffff")
    ax.set_facecolor("#ffffff")

    bars = ax.bar(labels, entropies, color=colors, width=0.46)
    for bar, val in zip(bars, entropies):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.07,
            f"{val:.2f}",
            ha="center",
            va="bottom",
            color="#181818",
            fontsize=9.5,
            fontweight="bold",
        )

    ax.set_ylabel("Entropi (bit)", color="#666666", fontsize=9.5)
    ax.set_title(
        "KARMAŞIKLIK KARŞILAŞTIRMASI",
        color="#181818",
        fontsize=11,
        fontweight="bold",
        pad=12,
    )
    ax.tick_params(colors="#333333", labelsize=9.5)
    ax.set_ylim(0, max(entropies + [1.0]) * 1.25)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#dcdcdc")
    ax.grid(axis="y", color="#efefef", linestyle="-", lw=0.8)
    ax.set_axisbelow(True)

    buf = io.BytesIO()
    plt.tight_layout()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()
