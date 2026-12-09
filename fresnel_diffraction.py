"""
Fresnel (Near-Field) Diffraction — Depth-Dependent Pattern Evolution

Simulates Fresnel diffraction from an aperture, showing how the pattern
evolves with propagation distance z (depth). Uses the Fresnel-Kirchhoff
integral via the angular spectrum / FFT method:

  E(u,v;z) = IFFT{ FFT{t(x,y)} · H(fx,fy;z) }

where H(fx,fy;z) = exp(i·2π·z·√(1/λ² - fx² - fy²)) is the transfer function
for free-space propagation (angular spectrum method).

Also supports the paraxial (Fresnel) approximation:
  H(fx,fy;z) ≈ exp(iπλz(fx² + fy²)) · exp(i·2πz/λ)

Shows:
  - Pattern evolution with z (multiple distances in one figure)
  - On-axis intensity vs z
  - Interactive slider for depth (if run interactively)
"""

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# ── Parameters ────────────────────────────────────────────────────────
LAMBDA = 0.5         # wavelength
N_GRID = 512         # grid size
Z_MAX  = 20.0        # maximum propagation distance
N_Z    = 9           # number of z values to show


def make_grid(n, extent=2.0):
    """Coordinate grid in aperture plane."""
    x = np.linspace(-extent, extent, n)
    return np.meshgrid(x, x)


# ── Apertures ─────────────────────────────────────────────────────────
def aperture_single_slit(X, Y, width=0.3):
    return (np.abs(X) <= width / 2).astype(float)


def aperture_double_slit(X, Y, width=0.15, separation=0.5):
    slit1 = (np.abs(X + separation / 2) <= width / 2).astype(float)
    slit2 = (np.abs(X - separation / 2) <= width / 2).astype(float)
    return slit1 + slit2


def aperture_circular(X, Y, radius=0.3):
    return (np.sqrt(X**2 + Y**2) <= radius).astype(float)


def aperture_square(X, Y, size=0.5):
    return ((np.abs(X) <= size / 2) & (np.abs(Y) <= size / 2)).astype(float)


# ── Angular Spectrum Propagation ──────────────────────────────────────
def propagate_angular_spectrum(field, lambda_, z, dx, exact=True):
    """
    Propagate a field by distance z using the angular spectrum method.

    exact=True: full Rayleigh-Sommerfeld (handles evanescent waves)
    exact=False: paraxial Fresnel approximation
    """
    n = field.shape[0]
    # Spatial frequency grid
    fx = np.fft.fftfreq(n, d=dx)
    FX, FY = np.meshgrid(fx, fx)

    k = 2 * np.pi / lambda_
    kz_sq = k**2 - (2 * np.pi)**2 * (FX**2 + FY**2)

    if exact:
        # Full angular spectrum — handle evanescent waves
        kz = np.sqrt(np.maximum(kz_sq, 0))
        # Evanescent waves decay exponentially
        H = np.where(kz_sq >= 0,
                     np.exp(1j * kz * z),
                     np.exp(-np.sqrt(-kz_sq) * z))
    else:
        # Paraxial (Fresnel) approximation
        H = np.exp(1j * np.pi * lambda_ * z * (FX**2 + FY**2)) * np.exp(1j * k * z)

    # Apply transfer function in frequency domain
    field_fft = np.fft.fft2(field)
    field_out = np.fft.ifft2(field_fft * H)
    return field_out


def compute_fresnel_pattern(aperture, lambda_, z, dx=None, exact=True):
    """Compute diffraction pattern at distance z from aperture."""
    n = aperture.shape[0]
    if dx is None:
        dx = 4.0 / n  # grid extent is [-2, 2]

    field_out = propagate_angular_spectrum(aperture, lambda_, z, dx, exact=exact)
    intensity = np.abs(field_out)**2
    return intensity


# ── Plotting ──────────────────────────────────────────────────────────
def plot_depth_evolution(aperture_func, title, params=None, cmap="inferno"):
    """Show diffraction pattern at multiple propagation distances."""
    X, Y = make_grid(N_GRID, extent=2.0)

    if params is None:
        aperture = aperture_func(X, Y)
    else:
        aperture = aperture_func(X, Y, **params)

    dx = 4.0 / N_GRID
    z_values = np.linspace(0.1, Z_MAX, N_Z)

    fig, axes = plt.subplots(2, N_Z // 2 + 1, figsize=(20, 7))
    fig.suptitle(title, fontsize=14, fontweight="bold")

    # Show aperture in first cell
    ax = axes[0][0]
    ax.imshow(aperture, cmap="gray", origin="lower", extent=[-2, 2, -2, 2])
    ax.set_title("Aperture\nz = 0", fontsize=10)
    ax.set_xlabel("x")

    for idx, z in enumerate(z_values):
        row, col = divmod(idx + 1, N_Z // 2 + 1)
        if row >= 2:
            break
        ax = axes[row][col]
        intensity = compute_fresnel_pattern(aperture, LAMBDA, z, dx, exact=True)

        # Normalize for display
        imax = intensity.max()
        display = np.clip(intensity / imax, 1e-4, None)

        ax.imshow(display, cmap=cmap, norm="log", origin="lower",
                  extent=[-2, 2, -2, 2], aspect="equal")
        ax.set_title(f"z = {z:.1f}", fontsize=10)
        if col == 0:
            ax.set_ylabel("y")

    # Hide unused
    for ax in axes.flat:
        if not ax.get_images():
            ax.set_visible(False)

    plt.tight_layout()
    out = f"fresnel_depth_{title.split()[0].lower()}.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    print(f"Saved: {out}")
    plt.close(fig)


def plot_on_axis_intensity(aperture_func, title, params=None):
    """Plot on-axis intensity vs propagation distance z."""
    X, Y = make_grid(N_GRID, extent=2.0)

    if params is None:
        aperture = aperture_func(X, Y)
    else:
        aperture = aperture_func(X, Y, **params)

    dx = 4.0 / N_GRID
    z_values = np.linspace(0.1, Z_MAX, 200)
    mid = N_GRID // 2

    on_axis = np.zeros_like(z_values)
    for i, z in enumerate(z_values):
        intensity = compute_fresnel_pattern(aperture, LAMBDA, z, dx, exact=True)
        on_axis[i] = intensity[mid, mid]

    fig, ax = plt.subplots(1, 1, figsize=(10, 5))
    ax.plot(z_values, on_axis / on_axis.max(), color="#e74c3c", linewidth=2)
    ax.set_xlabel("Propagation distance z")
    ax.set_ylabel("On-axis intensity (normalized)")
    ax.set_title(f"On-Axis Intensity vs Depth — {title}")
    ax.grid(True, alpha=0.3)
    ax.axhline(1.0, color="gray", linestyle="--", alpha=0.5, label="Max")
    ax.legend()

    out = f"fresnel_onaxis_{title.split()[0].lower()}.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    print(f"Saved: {out}")
    plt.close(fig)


def plot_fresnel_number_regimes(aperture_func, title, params=None):
    """
    Show the three regimes: near-field (Fresnel), intermediate, far-field (Fraunhofer).
    Uses the Fresnel number F = a²/(λz) to characterize the regime.
    """
    X, Y = make_grid(N_GRID, extent=2.0)

    if params is None:
        aperture = aperture_func(X, Y)
    else:
        aperture = aperture_func(X, Y, **params)

    dx = 4.0 / N_GRID
    # Characteristic size (half-width of aperture)
    a = 0.3  # typical half-width

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    regimes = [
        ("Near Field (Fresnel)\nF >> 1", 0.5),
        ("Intermediate\nF ≈ 1", 2.0),
        ("Far Field (Fraunhofer)\nF << 1", Z_MAX * 0.9),
    ]

    for ax, (regime_name, z) in zip(axes, regimes):
        intensity = compute_fresnel_pattern(aperture, LAMBDA, z, dx, exact=True)
        imax = intensity.max()
        display = np.clip(intensity / imax, 1e-4, None)

        F = a**2 / (LAMBDA * z)
        ax.imshow(display, cmap="inferno", norm="log", origin="lower",
                  extent=[-2, 2, -2, 2], aspect="equal")
        ax.set_title(f"{regime_name}\nz={z:.1f}, F={F:.1f}", fontsize=11)
        ax.set_xlabel("x / y")

    fig.suptitle(f"Fresnel Number Regimes — {title}\n(F = a²/λz)", fontsize=13, fontweight="bold")
    plt.tight_layout()
    out = f"fresnel_regimes_{title.split()[0].lower()}.png"
    fig.savefig(out, dpi=150, bbox_inches="tight")
    print(f"Saved: {out}")
    plt.close(fig)


def main():
    print("=" * 60)
    print("Fresnel Diffraction — Depth Evolution Simulation")
    print(f"  lambda = {LAMBDA}, grid = {N_GRID}x{N_GRID}, z_max = {Z_MAX}")
    print("=" * 60)

    # 1. Single slit depth evolution
    plot_depth_evolution(aperture_single_slit, "Single Slit Fresnel Diffraction",
                         params={"width": 0.3})

    # 2. Double slit depth evolution
    plot_depth_evolution(aperture_double_slit, "Double Slit Fresnel Diffraction",
                         params={"width": 0.15, "separation": 0.5})

    # 3. Circular aperture depth evolution
    plot_depth_evolution(aperture_circular, "Circular Aperture Fresnel Diffraction",
                         params={"radius": 0.3})

    # 4. On-axis intensity for single slit
    plot_on_axis_intensity(aperture_single_slit, "Single Slit",
                           params={"width": 0.3})

    # 5. On-axis intensity for circular aperture (shows Poisson spot precursor)
    plot_on_axis_intensity(aperture_circular, "Circular Aperture",
                           params={"radius": 0.3})

    # 6. Fresnel number regimes
    plot_fresnel_number_regimes(aperture_single_slit, "Single Slit",
                                params={"width": 0.3})
    plot_fresnel_number_regimes(aperture_circular, "Circular Aperture",
                                params={"radius": 0.3})

    print("\nAll Fresnel diffraction figures saved!")


if __name__ == "__main__":
    main()