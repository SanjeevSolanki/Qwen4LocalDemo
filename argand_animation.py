"""
Animated Argand Diagram — Complex Wavefunction Time Evolution

Shows the complex wavefunction Ψ(x,t) = ψ₁(x)e^(-iE₁t) + ψ₂(x)e^(-iE₂t)
evaluated at a fixed position x₀, traced as a rotating vector in the
complex plane. Also shows |Ψ| and arg(Ψ) evolution.

Uses atomic units: ℏ = m = 1, L = 1.
"""

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.patches import FancyArrowPatch

# ── Physical constants ────────────────────────────────────────────────
H_BAR = 1.0
M     = 1.0
L     = 1.0


def energy(n):
    return n**2 * np.pi**2 * H_BAR**2 / (2.0 * M * L**2)


def wavefunction(n, x):
    return np.sqrt(2.0 / L) * np.sin(n * np.pi * x / L)


def psi_at(x0, t, n1=1, n2=2, c1=0.6, c2=0.8):
    """Complex Ψ(x₀, t) for superposition of two eigenstates."""
    norm = np.sqrt(c1**2 + c2**2)
    c1, c2 = c1 / norm, c2 / norm
    E1, E2 = energy(n1), energy(n2)
    psi1 = wavefunction(n1, np.array([x0]))[0]  # real
    psi2 = wavefunction(n2, np.array([x0]))[0]  # real
    return c1 * psi1 * np.exp(-1j * E1 * t / H_BAR) + \
           c2 * psi2 * np.exp(-1j * E2 * t / H_BAR)


def main():
    # Parameters
    x0 = 0.35          # fixed position in the box
    n1, n2 = 1, 2      # eigenstates
    c1, c2 = 0.6, 0.8  # superposition coefficients

    omega = energy(n2) - energy(n1)
    T_period = 2 * np.pi / omega
    T_cycles = 5.0
    fps = 30
    n_frames = int(T_cycles * T_period * fps)
    t_array = np.linspace(0, T_cycles * T_period, n_frames)

    # Pre-compute Ψ(x₀, t) for all frames
    psi_vals = np.array([psi_at(x0, t, n1, n2, c1, c2) for t in t_array])
    re_vals = psi_vals.real
    im_vals = psi_vals.imag
    abs_vals = np.abs(psi_vals)
    arg_vals = np.angle(psi_vals)

    # Scale factor for the Argand diagram
    max_abs = abs_vals.max() * 1.2

    # ── Figure layout: 3 panels ───────────────────────────────────────
    fig = plt.figure(figsize=(14, 5))
    fig.suptitle(
        f"Argand Diagram: Ψ(x₀={x0}, t) for n₁={n1} + n₂={n2} superposition",
        fontsize=14, fontweight="bold",
    )

    # Panel 1: Argand diagram with moving vector
    ax_arg = fig.add_subplot(1, 3, 1)
    ax_arg.set_aspect("equal")
    ax_arg.axhline(0, color="black", linewidth=0.5)
    ax_arg.axvline(0, color="black", linewidth=0.5)

    # Trail of past positions (faint)
    trail_line, = ax_arg.plot([], [], color="#e74c3c", alpha=0.15, linewidth=1)
    # Current vector
    arrow = FancyArrowPatch((0, 0), (1, 0), arrowstyle="-|>",
                            mutation_scale=20, color="#e74c3c", linewidth=2)
    ax_arg.add_patch(arrow)

    # Real and imaginary component projections
    re_line, = ax_arg.plot([], [], color="#3498db", linewidth=1.5, linestyle="--")
    im_line, = ax_arg.plot([], [], color="#2ecc71", linewidth=1.5, linestyle=":")

    # Current point
    dot, = ax_arg.plot([], [], "o", color="#e74c3c", markersize=8, zorder=5)

    time_text = ax_arg.text(0.02, 0.95, "", transform=ax_arg.transAxes,
                            fontsize=11, verticalalignment="top")
    val_text = ax_arg.text(0.02, 0.88, "", transform=ax_arg.transAxes,
                           fontsize=10, verticalalignment="top", color="gray")

    ax_arg.set_xlim(-max_abs, max_abs)
    ax_arg.set_ylim(-max_abs, max_abs)
    ax_arg.set_xlabel("Re(Ψ)")
    ax_arg.set_ylabel("Im(Ψ)")
    ax_arg.set_title("Complex Plane (Argand Diagram)")
    ax_arg.grid(True, alpha=0.3)

    # Panel 2: Re(Ψ) and Im(Ψ) vs time
    ax_re = fig.add_subplot(1, 3, 2)
    re_plot, = ax_re.plot([], [], color="#3498db", linewidth=1.5, label="Re(Ψ)")
    im_plot, = ax_re.plot([], [], color="#2ecc71", linewidth=1.5, label="Im(Ψ)")
    re_dot, = ax_re.plot([], [], "o", color="#3498db", markersize=6)
    im_dot, = ax_re.plot([], [], "o", color="#2ecc71", markersize=6)
    ax_re.axhline(0, color="black", linewidth=0.5)
    ax_re.set_xlim(0, t_array[-1])
    y_lim = max(abs(re_vals).max(), abs(im_vals).max()) * 1.2
    ax_re.set_ylim(-y_lim, y_lim)
    ax_re.set_xlabel("t (a.u.)")
    ax_re.set_ylabel("Value")
    ax_re.set_title("Real & Imaginary Parts vs Time")
    ax_re.legend(loc="upper right")
    ax_re.grid(True, alpha=0.3)

    # Panel 3: |Ψ| and arg(Ψ) vs time
    ax_mag = fig.add_subplot(1, 3, 3)
    abs_plot, = ax_mag.plot([], [], color="#e74c3c", linewidth=1.5, label="|Ψ|")
    arg_plot, = ax_mag.plot([], [], color="#9b59b6", linewidth=1.5, label="arg(Ψ)")
    abs_dot, = ax_mag.plot([], [], "o", color="#e74c3c", markersize=6)
    arg_dot, = ax_mag.plot([], [], "o", color="#9b59b6", markersize=6)
    ax_mag.axhline(0, color="black", linewidth=0.5, alpha=0.3)
    ax_mag.set_xlim(0, t_array[-1])
    ax_mag.set_ylim(-np.pi - 0.2, np.pi + 0.2)
    ax_mag.set_xlabel("t (a.u.)")
    ax_mag.set_ylabel("Value")
    ax_mag.set_title("|Ψ| and Phase arg(Ψ)")
    ax_mag.legend(loc="upper right")
    ax_mag.grid(True, alpha=0.3)

    fig.text(
        0.5, 0.02,
        f"T_period = {T_period:.2f} a.u.  |  ω = {omega:.2f}  |  "
        f"c₁={c1:.3f}, c₂={c2:.3f}",
        ha="center", fontsize=10, color="gray",
    )

    # Trail buffer (store last N points for the Argand trail)
    trail_len = 60
    trail_x = np.zeros(trail_len)
    trail_y = np.zeros(trail_len)
    state = {"trail_idx": 0}

    def update(frame):
        t = t_array[frame]
        re, im = re_vals[frame], im_vals[frame]
        abs_val, arg_val = abs_vals[frame], arg_vals[frame]

        # Update Argand arrow and dot
        arrow.set_positions((0, 0), (re, im))
        dot.set_data([re], [im])

        # Projections: horizontal line from origin to (re, 0), vertical to (0, im)
        re_line.set_data([0, re], [0, 0])
        im_line.set_data([re, re], [0, im])

        # Trail
        idx = state["trail_idx"]
        trail_x[idx] = re
        trail_y[idx] = im
        state["trail_idx"] = (idx + 1) % trail_len
        # Reorder for plotting
        if idx == 0:
            trail_line.set_data(trail_x, trail_y)
        else:
            trail_line.set_data(np.roll(trail_x, -state["trail_idx"]), np.roll(trail_y, -state["trail_idx"]))

        time_text.set_text(f"t = {t:.3f}")
        val_text.set_text(f"Ψ = {re:.3f} + {im:.3f}i\n|Ψ| = {abs_val:.3f}, arg = {arg_val:.2f} rad")

        # Time series updates
        t_slice = t_array[:frame + 1]
        re_plot.set_data(t_slice, re_vals[:frame + 1])
        im_plot.set_data(t_slice, im_vals[:frame + 1])
        re_dot.set_data([t], [re])
        im_dot.set_data([t], [im])

        abs_plot.set_data(t_slice, abs_vals[:frame + 1])
        arg_plot.set_data(t_slice, arg_vals[:frame + 1])
        abs_dot.set_data([t], [abs_val])
        arg_dot.set_data([t], [arg_val])

        return (arrow, dot, re_line, im_line, trail_line, time_text, val_text,
                re_plot, im_plot, re_dot, im_dot, abs_plot, arg_plot, abs_dot, arg_dot)

    anim = FuncAnimation(fig, update, frames=n_frames,
                         interval=1000 // fps, blit=True)

    out_path = "argand_animation.gif"
    print(f"Saving animation to {out_path} ({n_frames} frames)...")
    anim.save(out_path, writer="pillow", fps=fps)
    print(f"Animation saved to {out_path}")
    plt.close(fig)


if __name__ == "__main__":
    main()