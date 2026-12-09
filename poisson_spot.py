"""
Poisson's Spot (Arago Spot) — Fresnel Diffraction Around a Circular Obstacle

Demonstrates the famous experiment that confirmed the wave nature of light:
A circular opaque disk in the path of a coherent beam produces a bright spot
at the center of the geometric shadow.

Physics:
  - Every point on the edge of the obstacle contributes equally (same path length)
    to the center of the shadow → constructive interference → bright spot.
  - This was predicted by Fresnel's wave theory and "discovered" by Poisson
    as a supposed absurdity, then experimentally confirmed by Arago in 1818.

We simulate:
  1. Circular obstacle (disk) diffraction at various distances z
  2. On-axis intensity showing the bright Poisson spot
  3. Comparison: open circular aperture vs opaque disk (complementary)
  4. Rectangular aperture with circular obstacle (combined geometry)
  5. Depth evolution showing spot persistence

Uses angular spectrum propagation (exact, no paraxial approximation).
"""

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm


# ── Parameters ────────────────────────────────────────────────────────
LAMBDA = 0.05        # wavelength (small → many Fresnel zones, sharp spot)
N_GRID = 1024        # high resolution to resolve the spot
Z_VALUES = [1.0, 3.0, 5.0, 8.0, 12.0, 20.0]


def make_grid(n, extent=3.0):
    x = np.linspace(-extent, extent, n)
    return np.meshgrid(x, x)


# ── Angular spectrum propagation ──────────────────────────────────────
def propagate(field, lambda_, z, dx, exact=True):
    """Propagate field by distance z using angular spectrum method."""
    n = field.shape[0]
    fx = np.fft.fftfreq(n, d=dx)
    FX, FY = np.meshgrid(fx, fx)

    k = 2 * np.pi / lambda_
    kz_sq = k**2 - (2 * np.pi)**2 * (FX**2 + FY**2)

    if exact:
        kz = np.sqrt(np.maximum(kz_sq, 0))
        H = np.where(kz_sq >= 0,
                     np.exp(1j * kz * z),
                     np.exp(-np.sqrt(np.abs(kz_sq)) * z))
    else:
        H = np.exp(1j * np.pi * lambda_ * z * (FX**2 + FY**2)) * np.exp(1j * k * z)

    field_fft = np.fft.fft2(field)
    return np.fft.ifft2(field_fft * H)


# ── Aperture / obstacle functions ─────────────────────────────────────
def circular_obstacle(X, Y, radius=0.3):
    """Opaque circular disk — blocks light where r <= radius."""
    return (np.sqrt(X**2 + Y**2) > radius).astype(float)


def circular_aperture(X, Y, radius=0.3):
    """Open circular aperture — complementary to obstacle."""
    return (np.sqrt(X**2 + Y**2) <= radius).astype(float)


def rectangular_with_obstacle(X, Y, rect_wx=2.0, rect_wy=2.0, obs_radius=0.3):
    """Rectangular aperture with a circular opaque obstacle in the center."""
    rect = ((np.abs(X) <= rect_wx / 2) & (np.abs(Y) <= rect_wy / 2)).astype(float)
    obstacle = (np.sqrt(X**2 + Y**2) <= obs_radius).astype(float)
    return rect * (1 - obstacle)


def rectangular_aperture(X, Y, rect_wx=2.0, rect_wy=2.0):
    """Plain rectangular aperture (no obstacle) for comparison."""
    return ((np.abs(X) <= rect_wx / 2) & (np.abs(Y) <= rect_wy / 2)).astype(float)


# ── Visualization ─────────────────────────────────────────────────────
def plot_poisson_spot_depth():
    """Show the Poisson spot evolving with propagation distance."""
    X, Y = make_grid(N_GRID, extent=3.0)
    dx = 6.0 / N_GRID

    obstacle = circular_obstacle(X, Y, radius=0.3)
    n_z = len(Z_VALUES)

    fig, axes = plt.subplots(1, n_z + 1, figsize=(22, 5))
    fig.suptitle("Poisson's Spot (Arago Spot) — Evolution with Distance z",
                 fontsize=14, fontweight="bold")

    # Aperture panel
    ax = axes[0]
    ax.imshow(obstacle, cmap="gray", origin="lower", extent=[-3, 3, -3, 3])
    ax.set_title("Obstacle\n(opaque disk)", fontsize=11)
    ax.set_xlabel("x")
    ax.plot(0, 0, "r+", markersize=12, markeredgewidth=2)

    for idx, z in enumerate(Z_VALUES):
        field_out = propagate(obstacle, LAMBDA, z, dx, exact=True)
        intensity = np.abs(field_out)**2

        ax = axes[idx + 1]
        # Use log scale to see both the bright spot and surrounding structure
        imax = intensity.max()
        display = np.clip(intensity / imax, 1e-5, None)

        ax.imshow(display, cmap="inferno", norm=LogNorm(), origin="lower",
                  extent=[-3, 3, -3, 3], aspect="equal")
        ax.set_title(f"z = {z:.1f}", fontsize=11)
        # Mark the center (where Poisson spot appears)
        ax.plot(0, 0, "c+", markersize=12, markeredgewidth=2)
        if idx == 0:
            ax.set_ylabel("y")

    plt.tight_layout()
    fig.savefig("poisson_spot_depth.png", dpi=150, bbox_inches="tight")
    print("Saved: poisson_spot_depth.png")
    plt.close(fig)


def plot_on_axis_intensity():
    """On-axis intensity vs z — shows the Poisson spot appearing and persisting."""
    X, Y = make_grid(N_GRID, extent=3.0)
    dx = 6.0 / N_GRID

    obstacle = circular_obstacle(X, Y, radius=0.3)
    mid = N_GRID // 2

    z_range = np.linspace(0.5, 25.0, 300)
    on_axis = np.zeros_like(z_range)

    for i, z in enumerate(z_range):
        field_out = propagate(obstacle, LAMBDA, z, dx, exact=True)
        on_axis[i] = np.abs(field_out[mid, mid])**2

    # Also compute unobstructed (free propagation) reference
    open_field = np.ones_like(obstacle)  # uniform illumination
    free_on_axis = np.zeros_like(z_range)
    for i, z in enumerate(z_range):
        field_out = propagate(open_field, LAMBDA, z, dx, exact=True)
        free_on_axis[i] = np.abs(field_out[mid, mid])**2

    fig, ax = plt.subplots(1, 1, figsize=(10, 5))
    ax.plot(z_range, on_axis / on_axis.max(), color="#e74c3c", linewidth=2,
            label="With obstacle (Poisson spot)")
    ax.plot(z_range, free_on_axis / free_on_axis.max(), color="gray",
            linewidth=1, linestyle="--", alpha=0.5, label="Unobstructed (reference)")
    ax.set_xlabel("Propagation distance z")
    ax.set_ylabel("On-axis intensity (normalized)")
    ax.set_title("Poisson Spot: On-Axis Intensity vs Distance\n"
                 "Bright spot persists at all distances (constructive interference)",
                 fontsize=12)
    ax.grid(True, alpha=0.3)
    ax.legend()
    ax.axvline(5.0, color="blue", linestyle=":", alpha=0.5)
    ax.text(5.2, 0.8, "z = 5\n(spot visible)", fontsize=9, color="blue")

    fig.savefig("poisson_spot_onaxis.png", dpi=150, bbox_inches="tight")
    print("Saved: poisson_spot_onaxis.png")
    plt.close(fig)


def plot_complementary():
    """Babinet's principle: aperture + obstacle = full wave. Show both."""
    X, Y = make_grid(N_GRID, extent=3.0)
    dx = 6.0 / N_GRID
    z = 5.0

    aperture = circular_aperture(X, Y, radius=0.3)
    obstacle = circular_obstacle(X, Y, radius=0.3)
    full = np.ones_like(aperture)

    cases = [
        ("Open Aperture\n(light through hole)", aperture),
        ("Opaque Disk\n(obstacle)", obstacle),
        ("Unobstructed\n(reference)", full),
    ]

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle("Babinet's Principle: Aperture + Obstacle = Full Wave\n"
                 "(Complementary diffraction patterns)", fontsize=13, fontweight="bold")

    for ax, (title, field) in zip(axes, cases):
        field_out = propagate(field, LAMBDA, z, dx, exact=True)
        intensity = np.abs(field_out)**2
        imax = intensity.max()
        display = np.clip(intensity / imax, 1e-5, None)

        ax.imshow(display, cmap="inferno", norm=LogNorm(), origin="lower",
                  extent=[-3, 3, -3, 3], aspect="equal")
        ax.set_title(title, fontsize=11)
        ax.plot(0, 0, "c+", markersize=12, markeredgewidth=2)
        ax.set_xlabel("x")

    axes[0].set_ylabel("y")
    plt.tight_layout()
    fig.savefig("poisson_spot_complementary.png", dpi=150, bbox_inches="tight")
    print("Saved: poisson_spot_complementary.png")
    plt.close(fig)


def plot_rectangular_with_obstacle():
    """Rectangular aperture with circular obstacle — Poisson spot in rectangular shadow."""
    X, Y = make_grid(N_GRID, extent=3.0)
    dx = 6.0 / N_GRID

    rect_obs = rectangular_with_obstacle(X, Y, rect_wx=2.0, rect_wy=2.0, obs_radius=0.4)
    rect_plain = rectangular_aperture(X, Y, rect_wx=2.0, rect_wy=2.0)

    z_values_show = [2.0, 5.0, 10.0, 20.0]

    fig, axes = plt.subplots(2, len(z_values_show) + 1, figsize=(20, 9))
    fig.suptitle("Rectangular Aperture with Circular Obstacle — Poisson's Spot",
                 fontsize=14, fontweight="bold")

    # Top row: with obstacle
    ax = axes[0][0]
    ax.imshow(rect_obs, cmap="gray", origin="lower", extent=[-3, 3, -3, 3])
    ax.set_title("Aperture + Obstacle\n(z = 0)", fontsize=11)
    ax.set_ylabel("With obstacle")

    for idx, z in enumerate(z_values_show):
        field_out = propagate(rect_obs, LAMBDA, z, dx, exact=True)
        intensity = np.abs(field_out)**2
        imax = intensity.max()
        display = np.clip(intensity / imax, 1e-5, None)

        ax = axes[0][idx + 1]
        ax.imshow(display, cmap="inferno", norm=LogNorm(), origin="lower",
                  extent=[-3, 3, -3, 3], aspect="equal")
        ax.set_title(f"z = {z:.1f}", fontsize=11)
        ax.plot(0, 0, "c+", markersize=12, markeredgewidth=2)

    # Bottom row: plain rectangular (no obstacle) for comparison
    ax = axes[1][0]
    ax.imshow(rect_plain, cmap="gray", origin="lower", extent=[-3, 3, -3, 3])
    ax.set_title("Plain Rectangle\n(z = 0)", fontsize=11)
    ax.set_ylabel("No obstacle")

    for idx, z in enumerate(z_values_show):
        field_out = propagate(rect_plain, LAMBDA, z, dx, exact=True)
        intensity = np.abs(field_out)**2
        imax = intensity.max()
        display = np.clip(intensity / imax, 1e-5, None)

        ax = axes[1][idx + 1]
        ax.imshow(display, cmap="inferno", norm=LogNorm(), origin="lower",
                  extent=[-3, 3, -3, 3], aspect="equal")
        ax.set_title(f"z = {z:.1f}", fontsize=11)

    plt.tight_layout()
    fig.savefig("poisson_spot_rectangular.png", dpi=150, bbox_inches="tight")
    print("Saved: poisson_spot_rectangular.png")
    plt.close(fig)


def plot_spot_cross_section():
    """Detailed cross-section through the Poisson spot showing its brightness."""
    X, Y = make_grid(N_GRID, extent=3.0)
    dx = 6.0 / N_GRID

    obstacle = circular_obstacle(X, Y, radius=0.3)
    z = 5.0

    field_out = propagate(obstacle, LAMBDA, z, dx, exact=True)
    intensity = np.abs(field_out)**2
    mid = N_GRID // 2

    # Horizontal cut through center
    x_coords = np.linspace(-3, 3, N_GRID)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))
    fig.suptitle("Poisson Spot — Cross-Section Detail", fontsize=13, fontweight="bold")

    # Full horizontal cut
    ax1.plot(x_coords, intensity[mid, :] / intensity.max(), color="#e74c3c", linewidth=1.5)
    ax1.set_xlabel("x")
    ax1.set_ylabel("Intensity (normalized)")
    ax1.set_title(f"Horizontal cut through center (z = {z})")
    ax1.grid(True, alpha=0.3)
    ax1.annotate("Poisson spot", xy=(0, intensity[mid, mid] / intensity.max()),
                 xytext=(0.5, 0.8), fontsize=12, color="blue",
                 arrowprops=dict(arrowstyle="->", color="blue"))

    # Zoomed-in view of the spot region
    zoom_mask = np.abs(x_coords) < 0.5
    ax2.plot(x_coords[zoom_mask], intensity[mid, zoom_mask] / intensity.max(),
             color="#e74c3c", linewidth=2)
    ax2.set_xlabel("x")
    ax2.set_ylabel("Intensity (normalized)")
    ax2.set_title("Zoomed: Center of shadow (Poisson spot region)")
    ax2.grid(True, alpha=0.3)
    ax2.axvline(0, color="blue", linestyle=":", alpha=0.5)

    # Mark obstacle edge
    ax2.axvline(-0.3, color="gray", linestyle="--", alpha=0.5, label="Obstacle edge")
    ax2.axvline(0.3, color="gray", linestyle="--", alpha=0.5)
    ax2.legend()

    plt.tight_layout()
    fig.savefig("poisson_spot_crosssection.png", dpi=150, bbox_inches="tight")
    print("Saved: poisson_spot_crosssection.png")
    plt.close(fig)


def main():
    print("=" * 60)
    print("Poisson's Spot (Arago Spot) Simulation")
    print(f"  lambda = {LAMBDA}, grid = {N_GRID}x{N_GRID}")
    print(f"  Distances: {Z_VALUES}")
    print("=" * 60)

    plot_poisson_spot_depth()
    plot_on_axis_intensity()
    plot_complementary()
    plot_rectangular_with_obstacle()
    plot_spot_cross_section()

    print("\nAll Poisson spot figures saved!")
    print("\nPhysics summary:")
    print("  - The bright spot at the center of the geometric shadow")
    print("    is caused by constructive interference of waves")
    print("    diffracting around the obstacle edge.")
    print("  - All edge points have equal path length to the center,")
    print("    so they arrive in phase -> bright maximum.")
    print("  - This confirmed Fresnel's wave theory of light (1818).")


if __name__ == "__main__":
    main()