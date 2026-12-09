"""
Fraunhofer Diffraction Patterns — Numerical Simulation

Simulates far-field (Fraunhofer) diffraction for various apertures:
  - Single slit
  - Double slit
  - Circular aperture
  - Square aperture
  - Rectangular aperture

Uses the scalar diffraction integral in the Fraunhofer approximation:
  E(u,v) ∝ FT{t(x,y)} evaluated at spatial frequencies (u/λz, v/λz)

All computations use atomic-like normalized units (λ = 1, z = 1).
"""

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm


# ── Parameters ────────────────────────────────────────────────────────
LAMBDA = 1.0       # wavelength (normalized)
Z_OBS  = 10.0      # observation distance
N_GRID = 512       # grid size for aperture and observation plane

# Observation plane extent (in frequency units, scaled by λz)
OBS_EXTENT = 5.0


def make_grid(n=N_GRID, extent=1.0):
    """Create a centered coordinate grid."""
    x = np.linspace(-extent, extent, n)
    return np.meshgrid(x, x)


def aperture_single_slit(X, Y, width=0.3):
    """Single vertical slit of given width."""
    return (np.abs(X) <= width / 2).astype(float)


def aperture_double_slit(X, Y, width=0.15, separation=0.5):
    """Two vertical slits separated by distance d."""
    slit1 = (np.abs(X + separation / 2) <= width / 2).astype(float)
    slit2 = (np.abs(X - separation / 2) <= width / 2).astype(float)
    return slit1 + slit2


def aperture_circular(X, Y, radius=0.3):
    """Circular aperture."""
    return (np.sqrt(X**2 + Y**2) <= radius).astype(float)


def aperture_square(X, Y, size=0.5):
    """Square aperture."""
    return ((np.abs(X) <= size / 2) & (np.abs(Y) <= size / 2)).astype(float)


def aperture_rectangle(X, Y, width_x=0.6, width_y=0.3):
    """Rectangular aperture."""
    return ((np.abs(X) <= width_x / 2) & (np.abs(Y) <= width_y / 2)).astype(float)


def fraunhofer_diffraction(aperture, lambda_=LAMBDA, z_obs=Z_OBS, n_obs=N_GRID):
    """
    Compute Fraunhofer diffraction pattern via 2D FFT of the aperture.

    The far-field amplitude is proportional to the Fourier transform
    of the aperture function, evaluated at spatial frequencies
    f_x = u/(λz), f_y = v/(λz).

    Returns intensity |E|² on an observation grid.
    """
    n = aperture.shape[0]
    dx = 2.0 / n  # pixel spacing in aperture plane (extent = [-1, 1])

    # Compute FFT with proper scaling and frequency axis
    E = np.fft.fft2(aperture) * dx * dx
    E = np.fft.fftshift(E)

    # Frequency grid: f_x = k_x / (λ z), where k_x is the FFT spatial freq
    freqs = np.fft.fftshift(np.fft.fftfreq(n, d=dx))
    # Scale to observation plane coordinates: u = f * λ * z
    u_grid, v_grid = np.meshgrid(freqs * lambda_ * z_obs, freqs * lambda_ * z_obs)

    intensity = np.abs(E)**2
    return intensity, u_grid, v_grid


def plot_pattern(ax, intensity, u_grid, v_grid, title, cmap="inferno", log_scale=False):
    """Plot a diffraction pattern on a given axes."""
    if log_scale:
        # Clip small values for log display
        imax = intensity.max()
        display = np.clip(intensity, imax * 1e-6, None)
        im = ax.imshow(display, cmap=cmap, norm=LogNorm(), origin="lower",
                        extent=[u_grid.min(), u_grid.max(),
                                v_grid.min(), v_grid.max()])
    else:
        im = ax.imshow(intensity, cmap=cmap, origin="lower",
                        extent=[u_grid.min(), u_grid.max(),
                                v_grid.min(), v_grid.max()],
                        aspect="equal")

    ax.set_title(title, fontsize=12)
    ax.set_xlabel("u (observation plane)")
    ax.set_ylabel("v (observation plane)")
    plt.colorbar(im, ax=ax, label="Intensity", shrink=0.8)


def plot_1d_cut(ax, intensity, u_grid, title, cut_axis="horizontal"):
    """Plot a 1D cross-section through the center of the pattern."""
    n = intensity.shape[0]
    mid = n // 2

    if cut_axis == "horizontal":
        profile = intensity[mid, :]
        x_label = "u"
    else:
        profile = intensity[:, mid]
        x_label = "v"

    ax.plot(u_grid[mid, :], profile, color="#e74c3c", linewidth=1.5)
    ax.set_title(title, fontsize=11)
    ax.set_xlabel(f"{x_label}")
    ax.set_ylabel("Intensity (normalized)")
    ax.grid(True, alpha=0.3)


def main():
    # Create aperture grids
    X, Y = make_grid(N_GRID, extent=1.0)

    # Define apertures
    apertures = {
        "Single Slit\n(width = 0.3)": aperture_single_slit(X, Y, width=0.3),
        "Double Slit\n(width=0.15, d=0.5)": aperture_double_slit(X, Y, width=0.15, separation=0.5),
        "Circular Aperture\n(radius = 0.3)": aperture_circular(X, Y, radius=0.3),
        "Square Aperture\n(size = 0.5)": aperture_square(X, Y, size=0.5),
        "Rectangular Aperture\n(0.6 × 0.3)": aperture_rectangle(X, Y, width_x=0.6, width_y=0.3),
    }

    # ── Figure 1: 2D diffraction patterns ─────────────────────────────
    fig, axes = plt.subplots(2, 3, figsize=(18, 12))
    fig.suptitle("Fraunhofer Diffraction Patterns (2D Intensity)", fontsize=16, fontweight="bold")

    for idx, (name, aperture) in enumerate(apertures.items()):
        row, col = divmod(idx, 3)
        ax = axes[row][col] if row < 2 else None
        if ax is None:
            continue

        intensity, u_grid, v_grid = fraunhofer_diffraction(aperture)
        plot_pattern(ax, intensity, u_grid, v_grid, name, log_scale=True)

    # Hide unused subplot
    axes[1][2].set_visible(False)
    plt.tight_layout()
    fig.savefig("fraunhofer_patterns_2d.png", dpi=150, bbox_inches="tight")
    print("Saved: fraunhofer_patterns_2d.png")
    plt.close(fig)

    # ── Figure 2: Apertures + 1D intensity cuts ───────────────────────
    fig, axes = plt.subplots(2, 5, figsize=(20, 8))
    fig.suptitle("Aperture Functions & Horizontal Intensity Cuts", fontsize=14, fontweight="bold")

    for idx, (name, aperture) in enumerate(apertures.items()):
        # Top row: aperture
        ax_ap = axes[0][idx]
        ax_ap.imshow(aperture, cmap="gray", origin="lower", extent=[-1, 1, -1, 1])
        ax_ap.set_title(name.split("\n")[0], fontsize=10)
        ax_ap.set_xlabel("x")
        ax_ap.set_ylabel("y")

        # Bottom row: 1D cut
        intensity, u_grid, v_grid = fraunhofer_diffraction(aperture)
        ax_cut = axes[1][idx]
        plot_1d_cut(ax_cut, intensity, u_grid, f"{name.split(chr(10))[0]} — 1D cut")

    plt.tight_layout()
    fig.savefig("fraunhofer_patterns_1d.png", dpi=150, bbox_inches="tight")
    print("Saved: fraunhofer_patterns_1d.png")
    plt.close(fig)

    # ── Figure 3: Side-by-side comparison (log scale) ─────────────────
    fig, axes = plt.subplots(1, 5, figsize=(22, 4.5))
    fig.suptitle("Fraunhofer Diffraction — Log-Scale Intensity Comparison", fontsize=14, fontweight="bold")

    for idx, (name, aperture) in enumerate(apertures.items()):
        intensity, u_grid, v_grid = fraunhofer_diffraction(aperture)
        ax = axes[idx]
        imax = intensity.max()
        display = np.clip(intensity, imax * 1e-6, None)
        ax.imshow(display, cmap="inferno", norm=LogNorm(), origin="lower",
                  extent=[u_grid.min(), u_grid.max(), v_grid.min(), v_grid.max()],
                  aspect="equal")
        ax.set_title(name.split("\n")[0], fontsize=10)
        ax.set_xlabel("u")
        ax.set_ylabel("v")

    plt.tight_layout()
    fig.savefig("fraunhofer_comparison.png", dpi=150, bbox_inches="tight")
    print("Saved: fraunhofer_comparison.png")
    plt.close(fig)

    print("\nDone! All diffraction patterns saved.")


if __name__ == "__main__":
    main()