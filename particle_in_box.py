"""
Particle in a 1D Infinite Square Well — Numerical Solutions & Plots

Solves the time-independent Schrödinger equation for a particle confined
in a box of width L and plots:
  - Wave functions ψ_n(x) for n = 1..5
  - Probability densities |ψ_n(x)|²
  - Energy level diagram E_n vs n
"""

import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")  # non-interactive backend for headless saving
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.ticker import MultipleLocator

# ── Physical constants (in atomic units: ℏ = m = 1) ───────────────────
H_BAR = 1.0          # reduced Planck constant
M     = 1.0          # particle mass
L     = 1.0          # box width


def energy(n: int, L: float = L, h_bar: float = H_BAR, m: float = M) -> float:
    """E_n = n² π² ℏ² / (2 m L²)"""
    return n**2 * np.pi**2 * h_bar**2 / (2.0 * m * L**2)


def wavefunction(n: int, x: np.ndarray, L: float = L) -> np.ndarray:
    """Normalized ψ_n(x) = √(2/L) sin(nπx/L)"""
    return np.sqrt(2.0 / L) * np.sin(n * np.pi * x / L)


def main() -> None:
    # Grid inside the box
    x = np.linspace(0, L, 1000)
    n_values = [1, 2, 3, 4, 5]

    colors = ["#e74c3c", "#3498db", "#2ecc71", "#9b59b6", "#f39c12"]

    # ── Figure with 3 subplots ────────────────────────────────────────
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle("Particle in a 1D Infinite Square Well", fontsize=16, fontweight="bold")

    # --- 1. Wave functions ψ_n(x) ------------------------------------
    ax1 = axes[0]
    for n, c in zip(n_values, colors):
        psi = wavefunction(n, x)
        ax1.plot(x, psi, color=c, linewidth=2, label=f"n={n}")
        # Offset energy labels on the right
        ax1.annotate(
            f"Eₙ={energy(n):.1f}",
            xy=(L, psi[-1]),
            fontsize=9,
            color=c,
            va="center",
        )

    ax1.axhline(0, color="black", linewidth=0.5)
    ax1.axvline(0, color="black", linewidth=0.5)
    ax1.axvline(L, color="black", linewidth=0.5, linestyle="--", alpha=0.5)
    ax1.set_xlabel("x")
    ax1.set_ylabel("ψₙ(x)")
    ax1.set_title("Wave Functions")
    ax1.legend(loc="upper left", fontsize=10)
    ax1.set_xlim(-0.05, L + 0.3)

    # --- 2. Probability densities |ψ_n|² ------------------------------
    ax2 = axes[1]
    for n, c in zip(n_values, colors):
        prob = wavefunction(n, x) ** 2
        ax2.plot(x, prob, color=c, linewidth=2, label=f"n={n}")

    ax2.axhline(0, color="black", linewidth=0.5)
    ax2.axvline(0, color="black", linewidth=0.5)
    ax2.axvline(L, color="black", linewidth=0.5, linestyle="--", alpha=0.5)
    ax2.set_xlabel("x")
    ax2.set_ylabel("|ψₙ(x)|²")
    ax2.set_title("Probability Densities")
    ax2.legend(loc="upper left", fontsize=10)
    ax2.set_xlim(-0.05, L + 0.3)

    # --- 3. Energy level diagram --------------------------------------
    ax3 = axes[2]
    for n, c in zip(n_values, colors):
        E_n = energy(n)
        ax3.hlines(E_n, 0.1, 0.9, color=c, linewidth=3)
        ax3.text(0.5, E_n + 1.5, f"n={n}  E={E_n:.2f}", ha="center", fontsize=10, color=c)

    # Shade the region below ground state (classically forbidden at T=0)
    ax3.axhspan(0, energy(1), alpha=0.08, color="red")
    ax3.text(0.5, energy(1) / 2, "Zero-point\nenergy", ha="center", fontsize=9, color="gray")

    ax3.set_xlabel("n (quantum number)")
    ax3.set_ylabel("Energy Eₙ")
    ax3.set_title("Energy Levels")
    ax3.set_xlim(0, 1)
    ax3.set_ylim(-2, energy(n_values[-1]) + 8)
    ax3.set_xticks(range(1, n_values[-1] + 1))

    plt.tight_layout()
    out_path = "particle_in_box.png"
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    print(f"Plot saved to {out_path}")

    # ── Print summary table ───────────────────────────────────────────
    print("\n  n   |  E_n (a.u.)  |  Nodes")
    print("------+---------------+-------")
    for n in n_values:
        print(f"  {n}   |  {energy(n):10.4f}   |  {n - 1}")

    plt.show()



def _x_matrix_element(m, n, L):
    """Analytic <m|x|n> for particle in a box (L=box width)."""
    if m == n:
        return L / 2.0
    if (m + n) % 2 == 0:
        return 0.0
    denom = m**2 - n**2
    return -8.0 * L * m * n / (np.pi**2 * denom**2)


def _p_matrix_element(m, n, h_bar, L):
    """Analytic <m|p|n> for particle in a box."""
    if m == n:
        return 0.0
    if (m + n) % 2 == 0:
        return 0.0
    k_sum = m + n
    k_diff = m - n
    int_sum = (2.0 * L / (k_sum * np.pi)) if k_sum % 2 != 0 else 0.0
    int_diff = (2.0 * L / (k_diff * np.pi)) if abs(k_diff) % 2 != 0 else 0.0
    integral = 0.5 * (int_sum + int_diff)
    prefactor = (2.0 / L) * (n * np.pi / L)
    return -1j * h_bar * prefactor * integral


def compute_expectations(n1, n2, c1, c2, t_array):
    """Compute <x>(t) and <p>(t) for superposition c1*psi_n1 + c2*psi_n2."""
    norm = np.sqrt(c1**2 + c2**2)
    c1, c2 = c1 / norm, c2 / norm

    E1 = energy(n1)
    E2 = energy(n2)
    delta_E = E2 - E1

    x_mn = _x_matrix_element(n1, n2, L)
    p_mn = _p_matrix_element(n1, n2, H_BAR, L)
    x_diag = L / 2.0  # <n|x|n> = L/2 for any eigenstate

    x_exp = np.zeros_like(t_array)
    p_exp = np.zeros_like(t_array)

    for i, t in enumerate(t_array):
        phase = np.exp(-1j * delta_E * t / H_BAR)
        x_exp[i] = x_diag + 2.0 * c1 * c2 * np.real(x_mn * phase)
        p_exp[i] = 2.0 * c1 * c2 * np.real(p_mn * phase)

    return x_exp, p_exp


def plot_expectations(n1=1, n2=2, c1=0.6, c2=0.8, T_cycles=4.0, fps=60):
    """Standalone plot of <x>(t) and <p>(t) for a superposition."""
    omega = (energy(n2) - energy(n1)) / H_BAR
    T_period = 2 * np.pi / omega
    t_array = np.linspace(0, T_cycles * T_period, int(T_cycles * T_period * fps))

    x_exp, p_exp = compute_expectations(n1, n2, c1, c2, t_array)

    fig, (ax_x, ax_p) = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    fig.suptitle(f"Expectation Values: n={n1} & n={n2} superposition",
                 fontsize=14, fontweight="bold")

    ax_x.plot(t_array, x_exp, color="#e74c3c", linewidth=2)
    ax_x.axhline(L / 2.0, color="gray", linestyle="--", alpha=0.5,
                 label=f"<x> diagonal = {L/2.0}")
    ax_x.set_ylabel("<x>(t)")
    ax_x.set_title("Position expectation <x>(t)")
    ax_x.legend()
    ax_x.grid(True, alpha=0.3)

    ax_p.plot(t_array, p_exp, color="#3498db", linewidth=2)
    ax_p.axhline(0, color="gray", linestyle="--", alpha=0.5)
    ax_p.set_ylabel("<p>(t)")
    ax_p.set_xlabel("t (a.u.)")
    ax_p.set_title("Momentum expectation <p>(t)")
    ax_p.grid(True, alpha=0.3)

    plt.tight_layout()
    out = "expectation_values.png"
    plt.savefig(out, dpi=150, bbox_inches="tight")
    print(f"Expectation values plot saved to {out}")
    plt.close(fig)


def animate_superposition(n1: int = 1, n2: int = 2,
                          c1: float = 0.6, c2: float = 0.8,
                          T_cycles: float = 4.0,
                          fps: int = 60) -> None:
    """
    Animate |Psi(x,t)|^2 for a superposition of two eigenstates,
    with real-time markers showing <x>(t) and <p>(t).
    """
    norm = np.sqrt(c1**2 + c2**2)
    c1, c2 = c1 / norm, c2 / norm

    x = np.linspace(0, L, 1000)
    E1, E2 = energy(n1), energy(n2)
    omega = (E2 - E1) / H_BAR
    T_period = 2 * np.pi / omega

    psi_n1 = wavefunction(n1, x)
    psi_n2 = wavefunction(n2, x)

    # Pre-compute expectation values for all frames
    n_frames = int(T_cycles * T_period * fps)
    t_array = np.linspace(0, T_cycles * T_period, n_frames)
    x_exp_arr, p_exp_arr = compute_expectations(n1, n2, c1, c2, t_array)

    # --- Layout: 3 panels (probability, <x>, <p>) ---
    fig = plt.figure(figsize=(14, 5))
    fig.suptitle(
        f"Time-Dependent Superposition: n={n1} & n={n2}",
        fontsize=14, fontweight="bold",
    )

    # Panel 1: |Psi(x,t)|^2
    ax_prob = fig.add_subplot(1, 3, 1)
    (line,) = ax_prob.plot([], [], color="#e74c3c", linewidth=2)
    x_marker_prob = ax_prob.axvline(L / 2.0, color="#e74c3c", linestyle=":", alpha=0.7, linewidth=1.5)
    ax_prob.set_xlabel("x")
    ax_prob.set_ylabel(r"$|\Psi(x,t)|^2$")
    ax_prob.set_xlim(0, L)
    y_max = 1.1 * max(psi_n1.max()**2, psi_n2.max()**2)
    ax_prob.set_ylim(0, y_max)
    ax_prob.axvline(0, color="black", linewidth=1.5)
    ax_prob.axvline(L, color="black", linewidth=1.5)

    time_text = ax_prob.text(
        0.02, 0.95, "", transform=ax_prob.transAxes,
        fontsize=11, verticalalignment="top",
    )
    coeff_text = ax_prob.text(
        0.02, 0.88, f"c1={c1:.3f}  c2={c2:.3f}",
        transform=ax_prob.transAxes,
        fontsize=10, verticalalignment="top", color="gray",
    )

    # Panel 2: <x>(t) with moving marker
    ax_x = fig.add_subplot(1, 3, 2)
    ax_x.plot(t_array, x_exp_arr, color="#e74c3c", linewidth=1.5, alpha=0.6)
    (x_dot,) = ax_x.plot([], [], "o", color="#e74c3c", markersize=8, zorder=5)
    ax_x.axhline(L / 2.0, color="gray", linestyle="--", alpha=0.4)
    ax_x.set_xlabel("t (a.u.)")
    ax_x.set_ylabel("<x>(t)")
    ax_x.set_title("<x>(t)")
    ax_x.grid(True, alpha=0.3)
    ax_x.set_xlim(0, t_array[-1])

    # Panel 3: <p>(t) with moving marker
    ax_p = fig.add_subplot(1, 3, 3)
    ax_p.plot(t_array, p_exp_arr, color="#3498db", linewidth=1.5, alpha=0.6)
    (p_dot,) = ax_p.plot([], [], "o", color="#3498db", markersize=8, zorder=5)
    ax_p.axhline(0, color="gray", linestyle="--", alpha=0.4)
    ax_p.set_xlabel("t (a.u.)")
    ax_p.set_ylabel("<p>(t)")
    ax_p.set_title("<p>(t)")
    ax_p.grid(True, alpha=0.3)
    ax_p.set_xlim(0, t_array[-1])

    fig.text(
        0.5, 0.02,
        f"T_revival = {T_period:.2f} a.u.  |  omega = {omega:.2f}",
        ha="center", fontsize=10, color="gray",
    )

    def update(frame: int):
        t = t_array[frame]
        phase1 = np.exp(-1j * E1 * t / H_BAR)
        phase2 = np.exp(-1j * E2 * t / H_BAR)
        Psi = c1 * psi_n1 * phase1 + c2 * psi_n2 * phase2
        prob = np.abs(Psi) ** 2

        line.set_data(x, prob)
        x_marker_prob.set_xdata([x_exp_arr[frame]])
        time_text.set_text(f"t = {t:.3f}")

        x_dot.set_data([t], [x_exp_arr[frame]])
        p_dot.set_data([t], [p_exp_arr[frame]])

        return (line, x_marker_prob, time_text, x_dot, p_dot)

    anim = FuncAnimation(
        fig, update, frames=n_frames,
        interval=1000 // fps, blit=True,
    )

    gif_path = "superposition_animation.gif"
    print(f"Saving animation to {gif_path} ({n_frames} frames)...")
    anim.save(gif_path, writer="pillow", fps=fps)
    print(f"Animation saved to {gif_path}")

    plt.close(fig)


if __name__ == "__main__":
    main()
    plot_expectations()
    animate_superposition()