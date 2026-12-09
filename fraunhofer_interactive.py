"""
Interactive Fraunhofer Diffraction — Real-Time Parameter Control

Uses matplotlib Sliders to vary:
  - Slit width (a)
  - Wavelength (λ)
  - Screen distance (z)
  - Slit separation (d, for double slit)

Aperture selector toggles between single slit, double slit, circular, square.

Requires an interactive backend (TkAgg / QtAgg). Run directly:
    python fraunhofer_interactive.py
"""

import numpy as np
import matplotlib
# Use interactive backend — switch to TkAgg or QtAgg depending on what's available
try:
    matplotlib.use("TkAgg")
except Exception:
    try:
        matplotlib.use("QtAgg")
    except Exception:
        matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, RadioButtons, Button


# ── Grid setup ────────────────────────────────────────────────────────
N_GRID = 256          # aperture grid (smaller for real-time performance)
OBS_N  = 256          # observation grid


def make_grid(n, extent=1.0):
    x = np.linspace(-extent, extent, n)
    return np.meshgrid(x, x)


# ── Aperture functions ────────────────────────────────────────────────
def aperture_single_slit(X, Y, width):
    return (np.abs(X) <= width / 2).astype(float)


def aperture_double_slit(X, Y, width, separation):
    slit1 = (np.abs(X + separation / 2) <= width / 2).astype(float)
    slit2 = (np.abs(X - separation / 2) <= width / 2).astype(float)
    return slit1 + slit2


def aperture_circular(X, Y, radius):
    return (np.sqrt(X**2 + Y**2) <= radius).astype(float)


def aperture_square(X, Y, size):
    return ((np.abs(X) <= size / 2) & (np.abs(Y) <= size / 2)).astype(float)


# ── Diffraction computation ───────────────────────────────────────────
def compute_diffraction(aperture, lambda_, z_obs, n_obs=OBS_N):
    """Fraunhofer diffraction via FFT."""
    n = aperture.shape[0]
    dx = 2.0 / n

    E = np.fft.fft2(aperture) * dx * dx
    E = np.fft.fftshift(E)

    freqs = np.fft.fftshift(np.fft.fftfreq(n, d=dx))
    u_grid, v_grid = np.meshgrid(freqs * lambda_ * z_obs, freqs * lambda_ * z_obs)

    intensity = np.abs(E)**2
    # Normalize to max = 1 for display
    intensity /= intensity.max()
    return intensity, u_grid, v_grid


# ── Main interactive figure ───────────────────────────────────────────
def main():
    X, Y = make_grid(N_GRID, extent=1.0)

    # State variables
    state = {
        "width": 0.3,
        "separation": 0.5,
        "lambda": 1.0,
        "z_obs": 10.0,
        "aperture_type": "Double Slit",
    }

    # Figure layout
    fig = plt.figure(figsize=(16, 9), facecolor="#1a1a2e")
    fig.suptitle("Interactive Fraunhofer Diffraction", fontsize=16,
                 fontweight="bold", color="white", y=0.98)

    # Main display axes (large, center-left)
    ax_main = fig.add_axes([0.05, 0.25, 0.55, 0.65])
    # Aperture preview (small, top-right)
    ax_aperture = fig.add_axes([0.68, 0.62, 0.28, 0.28])
    # 1D cut (bottom-right)
    ax_cut = fig.add_axes([0.68, 0.25, 0.28, 0.28])

    # ── Slider axes ───────────────────────────────────────────────────
    ax_width = fig.add_axes([0.05, 0.17, 0.55, 0.025])
    ax_sep   = fig.add_axes([0.05, 0.13, 0.55, 0.025])
    ax_lam   = fig.add_axes([0.05, 0.09, 0.55, 0.025])
    ax_z     = fig.add_axes([0.05, 0.05, 0.55, 0.025])

    # ── Radio buttons for aperture type ───────────────────────────────
    ax_radio = fig.add_axes([0.72, 0.35, 0.22, 0.22])
    radio = RadioButtons(ax_radio, ("Single Slit", "Double Slit", "Circular", "Square"),
                         activecolor="#e74c3c")
    ax_radio.set_title("Aperture Type", color="white", fontsize=11)
    for label in ax_radio.texts:
        label.set_color("white")

    # ── Create sliders ────────────────────────────────────────────────
    slider_width = Slider(ax_width, "Slit Width (a)", 0.02, 1.0,
                          valinit=state["width"], valstep=0.01, color="#e74c3c")
    slider_sep   = Slider(ax_sep, "Separation (d)", 0.1, 1.5,
                          valinit=state["separation"], valstep=0.01, color="#3498db")
    slider_lam   = Slider(ax_lam, "Wavelength (λ)", 0.2, 3.0,
                          valinit=state["lambda"], valstep=0.05, color="#2ecc71")
    slider_z     = Slider(ax_z, "Screen Distance (z)", 1.0, 30.0,
                          valinit=state["z_obs"], valstep=0.5, color="#f39c12")

    # Style sliders for dark background
    for sl in [slider_width, slider_sep, slider_lam, slider_z]:
        sl.label.set_color("white")

    # ── Update function ───────────────────────────────────────────────
    def update(val=None):
        state["width"] = slider_width.val
        state["separation"] = slider_sep.val
        state["lambda"] = slider_lam.val
        state["z_obs"] = slider_z.val

        # Build aperture based on type
        ap_type = state["aperture_type"]
        if ap_type == "Single Slit":
            aperture = aperture_single_slit(X, Y, state["width"])
        elif ap_type == "Double Slit":
            aperture = aperture_double_slit(X, Y, state["width"], state["separation"])
        elif ap_type == "Circular":
            aperture = aperture_circular(X, Y, state["width"] / 2)
        else:  # Square
            aperture = aperture_square(X, Y, state["width"])

        # Compute diffraction
        intensity, u_grid, v_grid = compute_diffraction(aperture, state["lambda"], state["z_obs"])

        # Display main pattern (log scale for dynamic range)
        ax_main.clear()
        ax_main.set_facecolor("#1a1a2e")
        display = np.clip(intensity, 1e-6, None)
        from matplotlib.colors import LogNorm
        im = ax_main.imshow(display, cmap="inferno", norm=LogNorm(),
                            origin="lower", aspect="equal")
        ax_main.set_title(f"{ap_type}  |  a={state['width']:.2f}, λ={state['lambda']:.2f}, z={state['z_obs']:.1f}",
                          color="white", fontsize=12)
        ax_main.set_xlabel("u (observation plane)", color="white")
        ax_main.set_ylabel("v (observation plane)", color="white")
        ax_main.tick_params(colors="white")

        # Aperture preview
        ax_aperture.clear()
        ax_aperture.set_facecolor("#1a1a2e")
        ax_aperture.imshow(aperture, cmap="gray", origin="lower", extent=[-1, 1, -1, 1])
        ax_aperture.set_title("Aperture t(x,y)", color="white", fontsize=10)
        ax_aperture.set_xlabel("x", color="white")
        ax_aperture.tick_params(colors="white")

        # 1D horizontal cut through center
        ax_cut.clear()
        ax_cut.set_facecolor("#1a1a2e")
        mid = intensity.shape[0] // 2
        ax_cut.plot(u_grid[mid, :], intensity[mid, :], color="#e74c3c", linewidth=1.5)
        ax_cut.set_title("1D Intensity Cut (horizontal)", color="white", fontsize=10)
        ax_cut.set_xlabel("u", color="white")
        ax_cut.set_ylabel("I (normalized)", color="white")
        ax_cut.tick_params(colors="white")
        ax_cut.grid(True, alpha=0.2, color="gray")

    # ── Radio button callback ─────────────────────────────────────────
    def on_radio(label):
        state["aperture_type"] = label
        update()

    radio.on_clicked(on_radio)

    # Connect sliders
    slider_width.on_changed(update)
    slider_sep.on_changed(update)
    slider_lam.on_changed(update)
    slider_z.on_changed(update)

    # Initial draw
    update()

    plt.show()


if __name__ == "__main__":
    main()