# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0] - 2026-12-09

> **Developed entirely using Qwen4** — all code, simulations, figures, reports, and documentation were AI-generated through natural language interaction. No manual coding.

### Added

#### Core Simulations
- **Particle in a Box** (`particle_in_box.py`): Solves the 1D infinite square well — wave functions ψₙ(x), probability densities |ψₙ|², energy level diagram (n=1..5), time-dependent superposition animation with ⟨x⟩(t) and ⟨p⟩(t) markers.
- **Argand Diagram** (`argand_animation.py`): Animated complex-plane visualization of Ψ(x₀,t) for a two-state superposition — rotating vector with trail, Re/Im time series, magnitude and phase evolution.
- **Fraunhofer Diffraction** (`fraunhofer_diffraction.py`): Far-field diffraction patterns for 5 apertures (single slit, double slit, circular, square, rectangular) via 2D FFT. Outputs 2D log-scale patterns, 1D cuts, and side-by-side comparison.
- **Interactive Fraunhofer** (`fraunhofer_interactive.py`): Real-time parameter control with matplotlib sliders — slit width, separation, wavelength, screen distance. Aperture type selector (radio buttons). Dark theme.
- **Fresnel Diffraction** (`fresnel_diffraction.py`): Near-field depth evolution using the angular spectrum method (exact Rayleigh-Sommerfeld propagator). Shows transition from geometric shadow to far-field pattern across Fresnel number regimes.
- **Poisson's Spot** (`poisson_spot.py`): Simulates the Arago spot experiment — circular obstacle diffraction, on-axis intensity persistence, Babinet's principle demonstration, rectangular aperture with circular obstacle, detailed cross-section.

#### Verification
- **Analytical Verification** (`verify_analytical.py`): Compares all simulations against closed-form solutions:
  - Single slit vs sinc² — exact match (max|diff| = 0.000000)
  - Double slit vs cos²·sinc² — exact match (max|diff| = 0.000000)
  - Circular aperture vs Airy [2J₁(x)/x]² — near-exact (max|diff| = 0.000360)
  - Fresnel on-axis vs grid convergence — converged (max|diff| = 0.000222)

#### Reporting
- **PNG Reports** (`generate_report.py`): Category-based contact sheets grouping all figures by topic (quantum mechanics, Fraunhofer, Fresnel, Poisson's spot).
- **PDF Report** (`generate_pdf_report.py`): Full landscape-A4 PDF with title page, theory explanations, all figures with captions, section references, and complete bibliography.

#### Packaging & Documentation
- `pyproject.toml` with package metadata, dependencies, optional extras (`report`, `dev`, `all`), CLI entry points, and build configuration.
- `README.md` with comprehensive theory background, usage examples, figure captions, project structure, references, and BibTeX citation.
- `LICENSE` — Apache License 2.0.
- `CHANGELOG.md` — this file.

#### CLI Entry Points
| Command | Description |
|---------|-------------|
| `optics-particle-box` | Run particle in box simulation |
| `optics-argand` | Generate Argand diagram animation |
| `optics-fraunhofer` | Compute Fraunhofer diffraction patterns |
| `optics-fraunhofer-interactive` | Interactive slider version |
| `optics-fraunhofer-gui` | GUI version (same as interactive) |
| `optics-fresnel` | Fresnel near-field depth evolution |
| `optics-poisson-spot` | Poisson's spot experiment |
| `optics-verify` | Run analytical verification |
| `optics-report` | Generate PNG contact sheet reports |
| `optics-pdf-report` | Generate PDF report |

### Dependencies
- numpy >= 1.24
- matplotlib >= 3.7
- scipy >= 1.10
- pillow >= 9.0
- reportlab >= 4.0 (optional, for PDF reports)

### Testing
- 212 tests passing (pytest)
- Ruff lint-clean (E, F, I, UP, B, C4, SIM rules)

---

## [0.1.0] - 2025-06-22

### Added
- Initial `paper_pipeline` module: PDF extraction, SQLite storage, hybrid search (FTS5/BM25 + sqlite-vec).
- `codes/` directory: PaperCoder multi-agent pipeline (planning, analysis, coding, debugging).
- Benchmark datasets and evaluation scripts.
- Basic project structure with pytest and ruff configuration.

---

[1.0.0]: https://github.com/going-doer/Paper2Code/releases/tag/v1.0.0
[0.1.0]: https://github.com/going-doer/Paper2Code/releases/tag/v0.1.0