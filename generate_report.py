"""
Final Review Report — All Generated Optics Figures Side by Side

Collects all diffraction/optics figures generated in this session
and produces a comprehensive report image for final review.
"""

import os
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


# All generated figures from this session
FIGURES = [
    ("particle_in_box.png", "Particle in Box: Wave Functions & Energy Levels"),
    ("expectation_values.png", "Expectation Values <x>(t), <p>(t)"),
    ("argand_animation.gif", None),  # skip GIF (animated)
    ("fraunhofer_patterns_2d.png", "Fraunhofer Diffraction: 2D Patterns (5 apertures)"),
    ("fraunhofer_patterns_1d.png", "Fraunhofer: Apertures & 1D Cuts"),
    ("fraunhofer_comparison.png", "Fraunhofer: Side-by-Side Comparison"),
    ("fresnel_depth_single.png", "Fresnel Depth Evolution: Single Slit"),
    ("fresnel_depth_double.png", "Fresnel Depth Evolution: Double Slit"),
    ("fresnel_depth_circular.png", "Fresnel Depth Evolution: Circular Aperture"),
    ("fresnel_onaxis_single.png", "Fresnel On-Axis Intensity: Single Slit"),
    ("fresnel_onaxis_circular.png", "Fresnel On-Axis Intensity: Circular"),
    ("fresnel_regimes_single.png", "Fresnel Regimes: Single Slit"),
    ("fresnel_regimes_circular.png", "Fresnel Regimes: Circular Aperture"),
    ("poisson_spot_depth.png", "Poisson Spot: Depth Evolution"),
    ("poisson_spot_onaxis.png", "Poisson Spot: On-Axis Intensity"),
    ("poisson_spot_complementary.png", "Poisson Spot: Babinet's Principle"),
    ("poisson_spot_rectangular.png", "Rectangular Aperture + Obstacle"),
    ("poisson_spot_crosssection.png", "Poisson Spot: Cross-Section Detail"),
]


def load_figure(path):
    """Load image, convert to RGB if needed."""
    if not os.path.exists(path):
        return None
    img = Image.open(path)
    if img.mode == "RGBA":
        # Composite onto white background
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        return bg
    return img.convert("RGB")


def make_report():
    """Create a multi-page report with all figures."""
    # Filter to existing PNG files
    valid = [(path, title) for path, title in FIGURES
             if title is not None and os.path.exists(path)]

    print(f"Found {len(valid)} figures for report")

    # Group by category
    categories = {
        "Quantum Mechanics (Particle in Box)": [],
        "Fraunhofer Diffraction (Far Field)": [],
        "Fresnel Diffraction (Near Field / Depth)": [],
        "Poisson's Spot (Arago Spot)": [],
    }

    for path, title in valid:
        if "particle_in_box" in path or "expectation" in path:
            categories["Quantum Mechanics (Particle in Box)"].append((path, title))
        elif "fraunhofer" in path:
            categories["Fraunhofer Diffraction (Far Field)"].append((path, title))
        elif "fresnel" in path:
            categories["Fresnel Diffraction (Near Field / Depth)"].append((path, title))
        elif "poisson" in path:
            categories["Poisson's Spot (Arago Spot)"].append((path, title))

    # Create report pages — one per category
    for cat_name, figs in categories.items():
        if not figs:
            continue

        n_figs = len(figs)
        n_rows = (n_figs + 1) // 2  # max 2 per row

        fig, axes = plt.subplots(n_rows, 2, figsize=(20, 5 * n_rows))
        fig.suptitle(f"Paper2Code Optics Report — {cat_name}",
                     fontsize=16, fontweight="bold", y=0.98)

        # Handle single row case
        if n_rows == 1:
            axes = axes[np.newaxis, :]

        for idx, (path, title) in enumerate(figs):
            row, col = divmod(idx, 2)
            ax = axes[row][col]
            img = load_figure(path)
            if img is not None:
                ax.imshow(img)
            ax.set_title(title, fontsize=11)
            ax.axis("off")

        # Hide unused axes
        total_axes = n_rows * 2
        for idx in range(n_figs, total_axes):
            row, col = divmod(idx, 2)
            axes[row][col].set_visible(False)

        plt.tight_layout(rect=[0, 0, 1, 0.96])
        out_name = f"report_{cat_name.split('(')[0].strip().replace(' ', '_').lower()}.png"
        fig.savefig(out_name, dpi=120, bbox_inches="tight", facecolor="white")
        print(f"Saved: {out_name}")
        plt.close(fig)

    # Create a single overview/contact sheet
    print("\nCreating contact sheet...")
    all_imgs = []
    all_titles = []
    for path, title in valid:
        img = load_figure(path)
        if img is not None:
            all_imgs.append(img)
            all_titles.append(title)

    # Grid layout: 4 columns
    n_cols = 4
    n_rows = (len(all_imgs) + n_cols - 1) // n_cols

    fig, axes = plt.subplots(n_rows, n_cols, figsize=(24, 5 * n_rows))
    if n_rows == 1:
        axes = axes[np.newaxis, :]

    fig.suptitle("Paper2Code — Complete Optics Simulation Report\n"
                 "Quantum Mechanics | Fraunhofer | Fresnel | Poisson's Spot",
                 fontsize=16, fontweight="bold", y=0.99)

    for idx in range(n_rows * n_cols):
        row, col = divmod(idx, n_cols)
        ax = axes[row][col]
        if idx < len(all_imgs):
            ax.imshow(all_imgs[idx])
            ax.set_title(all_titles[idx], fontsize=9)
        else:
            ax.set_visible(False)
        ax.axis("off")

    plt.tight_layout(rect=[0, 0, 1, 0.97])
    fig.savefig("report_contact_sheet.png", dpi=100, bbox_inches="tight", facecolor="white")
    print("Saved: report_contact_sheet.png")
    plt.close(fig)

    # Print summary
    print("\n" + "=" * 60)
    print("REPORT SUMMARY")
    print("=" * 60)
    for cat_name, figs in categories.items():
        print(f"\n  {cat_name}: {len(figs)} figures")
        for path, title in figs:
            size_kb = os.path.getsize(path) / 1024
            print(f"    - {title} ({size_kb:.0f} KB)")

    total_size = sum(os.path.getsize(p) for p, _ in valid) / (1024 * 1024)
    print(f"\n  Total: {len(valid)} figures, {total_size:.1f} MB")
    print("=" * 60)


if __name__ == "__main__":
    make_report()