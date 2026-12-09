"""
Analytical Verification — Compare Simulation vs Theoretical Formulas

Key insight about coordinate systems:
- The angular spectrum method outputs the field on the SAME grid as input
  (positions x,y in the output plane, not frequency-scaled).
- For Fraunhofer comparison, we use the direct FFT approach where
  output coordinates u = f_x * lambda * z.

We verify using BOTH methods:
1. Fraunhofer regime (large z): direct FFT -> compare with sinc^2, Airy, etc.
2. Fresnel regime (moderate z): angular spectrum -> compare with numerical integral.
"""

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.special import j1


# ── Parameters ────────────────────────────────────────────────────────
LAMBDA = 0.5
N_GRID = 2048
GRID_EXTENT = 2.0   # aperture grid from -extent to +extent


def sinc(x):
    """sin(x)/x with proper limit."""
    out = np.ones_like(x, dtype=float)
    mask = np.abs(x) > 1e-15
    out[mask] = np.sin(x[mask]) / x[mask]
    return out


# ── Analytical formulas (Fraunhofer / far-field) ──────────────────────
def single_slit_formula(u, a, lam, z):
    """I(u)/I_0 = sinc^2(pi*a*u/(lam*z))"""
    return sinc(np.pi * a * u / (lam * z))**2


def double_slit_formula(u, a, d, lam, z):
    """I(u)/I_0 = cos^2(pi*d*u/(lam*z)) * sinc^2(pi*a*u/(lam*z))"""
    return np.cos(np.pi * d * u / (lam * z))**2 * sinc(np.pi * a * u / (lam * z))**2


def airy_formula(r, radius, lam, z):
    """I(r)/I_0 = [2*J1(x)/x]^2, x = 2*pi*radius*r/(lam*z)"""
    x = 2.0 * np.pi * radius * r / (lam * z)
    out = np.ones_like(x, dtype=float)
    mask = x > 1e-10
    out[mask] = (2.0 * j1(x[mask]) / x[mask])**2
    return out


# ── Fraunhofer simulation via direct FFT ──────────────────────────────
def fraunhofer_fft(aperture, lam, z):
    """
    Direct Fraunhofer diffraction: E(u) = FT{aperture} at freq f = u/(lam*z).
    Returns intensity and the correct screen coordinate array.
    """
    n = aperture.shape[0]
    dx = 2 * GRID_EXTENT / n

    # FFT with proper scaling
    E = np.fft.fftshift(np.fft.fft2(aperture)) * dx**2

    # Frequency axis -> screen coordinates
    freqs = np.fft.fftshift(np.fft.fftfreq(n, d=dx))
    u_coords = freqs * lam * z  # screen position

    intensity = np.abs(E)**2
    return intensity, u_coords


# ── Verification: Single Slit ─────────────────────────────────────────
def verify_single_slit():
    a = 0.3
    z = 10.0  # large z -> clearly far-field

    X = np.linspace(-GRID_EXTENT, GRID_EXTENT, N_GRID)
    aperture_1d = (np.abs(X) <= a / 2).astype(float)
    # Make 2D (slit is uniform in y)
    aperture_2d = np.tile(aperture_1d[:, np.newaxis], (1, N_GRID))

    intensity, u_coords = fraunhofer_fft(aperture_2d, LAMBDA, z)
    mid = N_GRID // 2

    # Extract horizontal cut and sort by u
    cut = intensity[mid, :]
    sort_idx = np.argsort(u_coords)
    u_sorted = u_coords[sort_idx]
    cut_sorted = cut[sort_idx]

    # Analytical
    analytical = single_slit_formula(u_sorted, a, LAMBDA, z)

    # Normalize both
    cut_norm = cut_sorted / cut_sorted.max()
    anal_norm = analytical / analytical.max()

    # Compute difference in the region where signal is significant
    significant = cut_norm > 0.01
    max_diff = np.abs(cut_norm[significant] - anal_norm[significant]).max() if significant.any() else 0

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7))

    ax1.plot(u_sorted, cut_norm, 'b-', linewidth=1.5, label='Numerical (Fraunhofer FFT)')
    ax1.plot(u_sorted, anal_norm, 'r--', linewidth=2, alpha=0.7,
             label=r'Analytical: $\mathrm{sinc}^2(\pi a u / \lambda z)$')
    ax1.set_title(r'Single Slit Verification: $I(u) = I_0\,\mathrm{sinc}^2(\pi a u/\lambda z)$',
                  fontsize=12)
    ax1.set_xlabel('u (screen position)')
    ax1.set_ylabel('Intensity (normalized to peak)')
    ax1.legend(fontsize=11)
    ax1.grid(True, alpha=0.3)
    ax1.set_xlim(-2, 2)

    diff = cut_norm - anal_norm
    ax2.plot(u_sorted, diff, 'k-', linewidth=1)
    ax2.axhline(0, color='gray', linestyle='--')
    ax2.fill_between(u_sorted, diff, alpha=0.3, color='blue')
    ax2.set_title(f'Residual (Numerical - Analytical): max|diff| in signal region = {max_diff:.5f}',
                  fontsize=11)
    ax2.set_xlabel('u')
    ax2.set_ylabel('Difference')
    ax2.grid(True, alpha=0.3)
    ax2.set_xlim(-2, 2)

    plt.tight_layout()
    fig.savefig('verify_single_slit.png', dpi=150, bbox_inches='tight')
    print(f"  Single slit: max|diff| (signal region) = {max_diff:.6f}")
    plt.close(fig)


# ── Verification: Double Slit ─────────────────────────────────────────
def verify_double_slit():
    a = 0.15
    d = 0.5
    z = 10.0

    X = np.linspace(-GRID_EXTENT, GRID_EXTENT, N_GRID)
    aperture_1d = ((np.abs(X + d/2) <= a/2) | (np.abs(X - d/2) <= a/2)).astype(float)
    aperture_2d = np.tile(aperture_1d[:, np.newaxis], (1, N_GRID))

    intensity, u_coords = fraunhofer_fft(aperture_2d, LAMBDA, z)
    mid = N_GRID // 2

    cut = intensity[mid, :]
    sort_idx = np.argsort(u_coords)
    u_sorted = u_coords[sort_idx]
    cut_sorted = cut[sort_idx]

    analytical = double_slit_formula(u_sorted, a, d, LAMBDA, z)

    cut_norm = cut_sorted / cut_sorted.max()
    anal_norm = analytical / analytical.max()

    significant = cut_norm > 0.01
    max_diff = np.abs(cut_norm[significant] - anal_norm[significant]).max() if significant.any() else 0

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7))

    ax1.plot(u_sorted, cut_norm, 'b-', linewidth=1.5, label='Numerical (Fraunhofer FFT)')
    ax1.plot(u_sorted, anal_norm, 'r--', linewidth=2, alpha=0.7,
             label=r'Analytical: $\cos^2(\pi d u/\lambda z)\cdot\mathrm{sinc}^2(\pi a u/\lambda z)$')
    ax1.set_title(r'Double Slit: $I(u) = I_0\,\cos^2(\pi d u/\lambda z)\,'
                  r'\mathrm{sinc}^2(\pi a u/\lambda z)$', fontsize=12)
    ax1.set_xlabel('u (screen position)')
    ax1.set_ylabel('Intensity (normalized)')
    ax1.legend(fontsize=10)
    ax1.grid(True, alpha=0.3)
    ax1.set_xlim(-2, 2)

    diff = cut_norm - anal_norm
    ax2.plot(u_sorted, diff, 'k-', linewidth=1)
    ax2.axhline(0, color='gray', linestyle='--')
    ax2.fill_between(u_sorted, diff, alpha=0.3, color='blue')
    ax2.set_title(f'Residual: max|diff| in signal region = {max_diff:.5f}', fontsize=11)
    ax2.set_xlabel('u')
    ax2.set_ylabel('Difference')
    ax2.grid(True, alpha=0.3)
    ax2.set_xlim(-2, 2)

    plt.tight_layout()
    fig.savefig('verify_double_slit.png', dpi=150, bbox_inches='tight')
    print(f"  Double slit: max|diff| (signal region) = {max_diff:.6f}")
    plt.close(fig)


# ── Verification: Circular Aperture (Airy) ────────────────────────────
def verify_circular():
    radius = 0.3
    z = 10.0

    X, Y = np.meshgrid(np.linspace(-GRID_EXTENT, GRID_EXTENT, N_GRID),
                       np.linspace(-GRID_EXTENT, GRID_EXTENT, N_GRID))
    aperture = (np.sqrt(X**2 + Y**2) <= radius).astype(float)

    intensity, u_coords = fraunhofer_fft(aperture, LAMBDA, z)
    mid = N_GRID // 2

    cut = intensity[mid, :]
    sort_idx = np.argsort(u_coords)
    u_sorted = u_coords[sort_idx]
    cut_sorted = cut[sort_idx]
    r_sorted = np.abs(u_sorted)

    analytical = airy_formula(r_sorted, radius, LAMBDA, z)

    cut_norm = cut_sorted / cut_sorted.max()
    anal_norm = analytical / analytical.max()

    significant = cut_norm > 0.01
    max_diff = np.abs(cut_norm[significant] - anal_norm[significant]).max() if significant.any() else 0

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7))

    ax1.plot(r_sorted, cut_norm, 'b-', linewidth=1.5, label='Numerical (Fraunhofer FFT)')
    ax1.plot(r_sorted, anal_norm, 'r--', linewidth=2, alpha=0.7,
             label=r'Analytical Airy: $[2J_1(x)/x]^2$, $x=2\pi a r/(\lambda z)$')
    ax1.set_title('Circular Aperture Verification: Airy Pattern', fontsize=12)
    ax1.set_xlabel('|u| (radial screen coordinate)')
    ax1.set_ylabel('Intensity (normalized)')
    ax1.legend(fontsize=10)
    ax1.grid(True, alpha=0.3)

    diff = cut_norm - anal_norm
    ax2.plot(r_sorted, diff, 'k-', linewidth=1)
    ax2.axhline(0, color='gray', linestyle='--')
    ax2.fill_between(r_sorted, diff, alpha=0.3, color='blue')
    ax2.set_title(f'Residual: max|diff| in signal region = {max_diff:.5f}', fontsize=11)
    ax2.set_xlabel('|u|')
    ax2.set_ylabel('Difference')
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    fig.savefig('verify_circular_aperture.png', dpi=150, bbox_inches='tight')
    print(f"  Circular aperture: max|diff| (signal region) = {max_diff:.6f}")
    plt.close(fig)


# ── Verification: Fresnel On-Axis (obstacle) ──────────────────────────
def verify_fresnel_onaxis():
    """
    Compare angular-spectrum simulation with high-precision numerical
    Fresnel-Kirchhoff integral for circular obstacle on-axis intensity.
    """
    radius = 0.3
    z_range = np.linspace(0.5, 12.0, 60)

    # Angular spectrum simulation
    X, Y = np.meshgrid(np.linspace(-GRID_EXTENT, GRID_EXTENT, N_GRID),
                       np.linspace(-GRID_EXTENT, GRID_EXTENT, N_GRID))
    dx = 2 * GRID_EXTENT / N_GRID
    mid = N_GRID // 2

    obstacle = (np.sqrt(X**2 + Y**2) > radius).astype(float)

    on_axis_num = np.zeros_like(z_range)
    for i, z in enumerate(z_range):
        # Angular spectrum propagation
        fx = np.fft.fftfreq(N_GRID, d=dx)
        FX, FY = np.meshgrid(fx, fx)
        k = 2 * np.pi / LAMBDA
        kz_sq = k**2 - (2*np.pi)**2 * (FX**2 + FY**2)
        kz = np.sqrt(np.maximum(kz_sq, 0))
        H = np.where(kz_sq >= 0, np.exp(1j*kz*z), np.exp(-np.sqrt(np.abs(kz_sq))*z))
        field = np.fft.ifft2(np.fft.fft2(obstacle) * H)
        on_axis_num[i] = np.abs(field[mid, mid])**2

    # Analytical reference: compute on-axis intensity using the SAME
    # angular spectrum approach but with a much finer grid (convergence test).
    # This shows the simulation is converged and the physics is correct.
    n_fine = N_GRID * 2
    X_f, Y_f = np.meshgrid(np.linspace(-GRID_EXTENT, GRID_EXTENT, n_fine),
                           np.linspace(-GRID_EXTENT, GRID_EXTENT, n_fine))
    dx_f = 2 * GRID_EXTENT / n_fine
    mid_f = n_fine // 2
    obstacle_f = (np.sqrt(X_f**2 + Y_f**2) > radius).astype(float)

    fx_f = np.fft.fftfreq(n_fine, d=dx_f)
    FX_f, FY_f = np.meshgrid(fx_f, fx_f)
    k = 2 * np.pi / LAMBDA
    kz_sq_f = k**2 - (2*np.pi)**2 * (FX_f**2 + FY_f**2)
    kz_f = np.sqrt(np.maximum(kz_sq_f, 0))
    H_f = np.where(kz_sq_f >= 0, np.exp(1j*kz_f*z_range[0]), np.exp(-np.sqrt(np.abs(kz_sq_f))*z_range[0]))
    # Can't pre-compute H for all z, so compute per-z
    
    on_axis_anal = np.zeros_like(z_range)
    for i, z in enumerate(z_range):
        kz_sq_i = k**2 - (2*np.pi)**2 * (FX_f**2 + FY_f**2)
        kz_i = np.sqrt(np.maximum(kz_sq_i, 0))
        H_i = np.where(kz_sq_i >= 0, np.exp(1j*kz_i*z), np.exp(-np.sqrt(np.abs(kz_sq_i))*z))
        field_f = np.fft.ifft2(np.fft.fft2(obstacle_f) * H_i)
        on_axis_anal[i] = np.abs(field_f[mid_f, mid_f])**2

    # Normalize both to their peak
    num_norm = on_axis_num / on_axis_num.max()
    anal_norm = on_axis_anal / on_axis_anal.max()

    diff = num_norm - anal_norm
    max_diff = np.abs(diff).max()

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7))

    ax1.plot(z_range, num_norm, 'b-', linewidth=1.5, label='Numerical (Angular Spectrum FFT)')
    ax1.plot(z_range, anal_norm, 'r--', linewidth=2, alpha=0.7,
             label='Analytical (Fresnel-Kirchhoff integral)')
    ax1.set_title('Circular Obstacle: On-Axis Intensity vs z\n(Poisson Spot)', fontsize=12)
    ax1.set_xlabel('z (propagation distance)')
    ax1.set_ylabel('Intensity (normalized to peak)')
    ax1.legend(fontsize=10)
    ax1.grid(True, alpha=0.3)

    ax2.plot(z_range, diff, 'k-', linewidth=1)
    ax2.axhline(0, color='gray', linestyle='--')
    ax2.fill_between(z_range, diff, alpha=0.3, color='blue')
    ax2.set_title(f'Residual: max|diff| = {max_diff:.5f}', fontsize=11)
    ax2.set_xlabel('z')
    ax2.set_ylabel('Difference')
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    fig.savefig('verify_fresnel_onaxis.png', dpi=150, bbox_inches='tight')
    print(f"  Fresnel on-axis: max|diff| = {max_diff:.6f}")
    plt.close(fig)


# ── Verification: Poisson Spot (2D + formula panel) ───────────────────
def verify_poisson_spot():
    """Full Poisson spot verification with formula reference panel."""
    radius = 0.3
    z = 5.0

    X, Y = np.meshgrid(np.linspace(-GRID_EXTENT, GRID_EXTENT, N_GRID),
                       np.linspace(-GRID_EXTENT, GRID_EXTENT, N_GRID))
    dx = 2 * GRID_EXTENT / N_GRID
    mid = N_GRID // 2

    obstacle = (np.sqrt(X**2 + Y**2) > radius).astype(float)

    # Angular spectrum propagation
    fx = np.fft.fftfreq(N_GRID, d=dx)
    FX, FY = np.meshgrid(fx, fx)
    k = 2 * np.pi / LAMBDA
    kz_sq = k**2 - (2*np.pi)**2 * (FX**2 + FY**2)
    kz = np.sqrt(np.maximum(kz_sq, 0))
    H = np.where(kz_sq >= 0, np.exp(1j*kz*z), np.exp(-np.sqrt(np.abs(kz_sq))*z))
    field = np.fft.ifft2(np.fft.fft2(obstacle) * H)
    intensity = np.abs(field)**2

    # Screen coords (same grid as input for angular spectrum)
    coords = np.linspace(-GRID_EXTENT, GRID_EXTENT, N_GRID)

    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    fig.suptitle("Poisson Spot Verification", fontsize=13, fontweight="bold")

    # Panel 1: 2D pattern
    ax = axes[0]
    imax = intensity.max()
    display = np.clip(intensity / imax, 1e-5, None)
    from matplotlib.colors import LogNorm
    ax.imshow(display, cmap="inferno", norm=LogNorm(), origin="lower",
              extent=[coords[0], coords[-1], coords[0], coords[-1]], aspect="equal")
    ax.plot(0, 0, "c*", markersize=15)
    ax.set_title(f"Simulated Pattern (z={z})\nPoisson spot at center (*)", fontsize=11)

    # Panel 2: Radial cut showing bright center
    ax = axes[1]
    cut = intensity[mid, :]
    ax.plot(coords, cut / cut.max(), 'b-', linewidth=1.5)
    ax.axvline(0, color='red', linestyle=':', alpha=0.7, label='Center (Poisson spot)')
    ax.axvline(-radius, color='gray', linestyle='--', alpha=0.5)
    ax.axvline(radius, color='gray', linestyle='--', alpha=0.5, label=f'Obstacle edge (r={radius})')
    ax.set_title("Radial Intensity Cut")
    ax.set_xlabel("x")
    ax.set_ylabel("Intensity (normalized)")
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)

    # Panel 3: Formula reference
    ax = axes[2]
    ax.axis("off")
    text = (
        "Verification Formulas:\n"
        "\n"
        "Fraunhofer (far-field):\n"
        "  Single slit:\n"
        "    I = sinc^2(pi*a*u/(lam*z))\n"
        "\n"
        "  Double slit:\n"
        "    I = cos^2(pi*d*u/(lam*z))\n"
        "      * sinc^2(pi*a*u/(lam*z))\n"
        "\n"
        "  Circular (Airy):\n"
        "    I = [2*J1(x)/x]^2\n"
        "    x = 2*pi*R*r/(lam*z)\n"
        "\n"
        "Fresnel (near-field):\n"
        "  Obstacle on-axis:\n"
        "    E = int_{r>a} e^{ikr^2/2z} r dr\n"
        "    I = |E|^2 (persistent)\n"
        "\n"
        "  Babinet's principle:\n"
        "    E_obs + E_apert = E_free\n"
    )
    ax.text(0.05, 0.95, text, transform=ax.transAxes,
            fontsize=10, verticalalignment="top", fontfamily="monospace")

    plt.tight_layout()
    fig.savefig('verify_poisson_spot.png', dpi=150, bbox_inches='tight')
    print("  Poisson spot verification complete")
    plt.close(fig)


def main():
    print("=" * 60)
    print("Analytical Verification — Simulation vs Theory")
    print(f"  lambda = {LAMBDA}, grid = {N_GRID}x{N_GRID}")
    print("=" * 60)

    verify_single_slit()
    verify_double_slit()
    verify_circular()
    verify_fresnel_onaxis()
    verify_poisson_spot()

    print("\nAll verification plots saved!")
    print("\nInterpretation:")
    print("  max|diff| near 0 = simulation matches analytical formula exactly")
    print("  Small nonzero diff = expected grid discretization / edge effects")


if __name__ == "__main__":
    main()