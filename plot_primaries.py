#!/usr/bin/env python3

## ********************************************************************
## * Author: Taylor Contreras                                         *
## * Date: 2026-10-05                                                 *
## * Description: Plots the primary particle data from the simulation *
## ********************************************************************

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


BASE_DIR = Path(__file__).resolve().parent
CSV_FILE = BASE_DIR / "primary_particles.csv"
MODEL = "MP320"  # Models are "MP320" or "p385" 
FLUX_FILE = BASE_DIR / f"Fluxdata_{MODEL}.csv" 
PLOTS_DIR = BASE_DIR / "plots_primaries"

# Settings for the flux vs. primaries comparison
THETA_BIN_DEG = 5.0   # width of the polar-angle bins used for the primaries
WEDGE_DEG = 20.0      # full azimuthal width of the slice around the x-z plane
# Plot angle psi is the ORIGINAL flux-data angle: 0 = +z, 90 = -x, 180 = -z, 270 = +x.
# The generator axis is x. theta is measured from -x (psi = 90), matching the macro.
AXIS, U_NAME = "x", "z"


def load_data(csv_path: Path):
    if not csv_path.exists():
        raise FileNotFoundError(f"Primary particle CSV not found: {csv_path}")

    rows = []
    with csv_path.open("r", newline="") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            if len(row) != 9:
                continue
            try:
                rows.append(
                    {
                        "event_id": int(row["event_id"]),
                        "particle_name": row["particle_name"],
                        "x_cm": float(row["x_cm"]),
                        "y_cm": float(row["y_cm"]),
                        "z_cm": float(row["z_cm"]),
                        "px_MeV_c": float(row["px_MeV_c"]),
                        "py_MeV_c": float(row["py_MeV_c"]),
                        "pz_MeV_c": float(row["pz_MeV_c"]),
                        "kinetic_energy_MeV": float(row["kinetic_energy_MeV"]),
                    }
                )
            except (TypeError, ValueError):
                continue

    if not rows:
        raise ValueError(f"No primary particle entries were found in {csv_path}")

    return rows


def save_histogram(values, xlabel, ylabel, title, filename, bins=40):
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.hist(values, bins=bins, color="steelblue", edgecolor="black")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / filename, dpi=200)
    plt.close(fig)


def load_flux_data(csv_path: Path):
    angles = []
    fluxes = []
    with csv_path.open("r", newline="") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            if "angle" not in row or "flux" not in row:
                continue
            try:
                angles.append(float(row["angle"]))
                fluxes.append(float(row["flux"]))
            except (TypeError, ValueError):
                continue

    if not angles:
        raise ValueError(f"No flux data rows were found in {csv_path}")
    
    return np.asarray(angles, dtype=float), np.asarray(fluxes, dtype=float)


def save_flux_theta_weight_histogram(theta_deg, weights, filename):
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.bar(theta_deg, weights, width=np.diff(theta_deg).mean() if len(theta_deg) > 1 else 1.0,
           align="center", color="darkgreen", edgecolor="black", alpha=0.8)
    ax.set_xlabel(r"$\theta$ [deg]")
    ax.set_ylabel("Weight")
    ax.set_title("Fluxdata: theta vs weight")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / filename, dpi=200)
    plt.close(fig)


def save_position_scatter(x_values, y_values, xlabel, ylabel, title, filename):
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.scatter(x_values, y_values, s=8, alpha=0.8, c="darkorange")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / filename, dpi=200)
    plt.close(fig)


def axis_components(px, py, pz):
    """Momentum components (theta = 0 direction, in-slice, out-of-slice)."""
    return -px, pz, py


def fold_flux(flux_angles_deg, flux_values):
    """Fold the full-circle flux curve onto theta (0-180 deg from the generator axis).

    Returns theta, the flux on the right half (psi = 90 - theta), the flux on the
    left half (psi = 90 + theta) and the total emission 2*pi*int(flux_avg*sin(theta)),
    where flux_avg is the average of the two halves.
    """
    theta_fine = np.linspace(0.0, 180.0, 1801)
    flux_right = np.interp(90.0 - theta_fine, flux_angles_deg, flux_values, period=360.0)
    flux_left = np.interp(90.0 + theta_fine, flux_angles_deg, flux_values, period=360.0)
    t = np.deg2rad(theta_fine)
    integrand = 0.5 * (flux_right + flux_left) * np.sin(t)
    total_flux = 2.0 * np.pi * np.sum(0.5 * (integrand[1:] + integrand[:-1]) * np.diff(t))
    return theta_fine, flux_right, flux_left, total_flux


def save_flux_primary_comparison(flux_angles_deg, flux_values, px, py, pz):
    """Overlay the MP320 flux curve and the simulated primaries on the full circle.

    Conventions (same as the published figure):
      * plot angle psi: 0 deg = right, 90 deg = top, counterclockwise
      * the generator axis (AXIS) is vertical, so the polar angle from the axis
        is theta = |90 deg - psi|  (psi = 90 -> theta = 0, psi = 270 -> theta = 180)
      * the "right" side of the slice is the +u direction, where (axis, u, v)
        are cyclic global axes, e.g. (x, y, z) for AXIS = "x"

    The figure is a slice through the generator axis, so only primaries whose
    azimuth about the axis is within WEDGE_DEG/2 of the axis-u plane are used.
    The +u side gives psi = 90 - theta and the -u side gives psi = 90 + theta, so
    the two sides are independent measurements (nothing is mirrored).  Counts per
    theta bin are divided by the wedge's solid angle (per steradian, like the
    flux) and scaled so that the total emission matches the flux curve.
    """
    u_name = U_NAME

    # --- select the slice and get theta (from the generator axis) ----------
    axial, u, v = axis_components(px, py, pz)
    p_mag = np.sqrt(px**2 + py**2 + pz**2)
    theta_deg = np.rad2deg(np.arccos(np.clip(axial / p_mag, -1.0, 1.0)))
    phi = np.arctan2(v, u)                        # azimuth about the axis, 0 = +u
    half = np.deg2rad(WEDGE_DEG) / 2.0
    right = np.abs(phi) < half                    # +u side of the slice
    left = np.abs(phi) > np.pi - half             # -u side of the slice
    print(f"Comparison plot uses {int(right.sum() + left.sum())} of {len(theta_deg)} "
          f"primaries (wedge of {WEDGE_DEG:g} deg around the {AXIS}-{u_name} plane)")

    # --- counts per theta bin -> intensity per steradian ---------------------
    n_bins = int(round(180.0 / THETA_BIN_DEG))
    edges = np.linspace(0.0, 180.0, n_bins + 1)
    centers = 0.5 * (edges[:-1] + edges[1:])
    counts_r, _ = np.histogram(theta_deg[right], bins=edges)
    counts_l, _ = np.histogram(theta_deg[left], bins=edges)
    d_omega = np.deg2rad(WEDGE_DEG) * (np.cos(np.deg2rad(edges[:-1])) - np.cos(np.deg2rad(edges[1:])))

    # --- total emission of the flux curve (average of its two halves) --------
    order = np.argsort(flux_angles_deg)
    ang, flx = flux_angles_deg[order], flux_values[order]
    total_flux = fold_flux(ang, flx)[3]

    # --- scale so the primaries' total emission (all N) matches the flux -----
    scale = total_flux / len(theta_deg)
    prim_r, err_r = scale * counts_r / d_omega, scale * np.sqrt(counts_r) / d_omega
    prim_l, err_l = scale * counts_l / d_omega, scale * np.sqrt(counts_l) / d_omega
    psi_r = (90.0 - centers) % 360.0              # +z side
    psi_l = (90.0 + centers) % 360.0              # -z side

    # --- both sides in one closed curve for the polar plot --------------------
    psi = np.concatenate([psi_r, psi_l])
    val = np.concatenate([prim_r, prim_l])
    err = np.concatenate([err_r, err_l])
    srt = np.argsort(psi)
    psi, val, err = psi[srt], val[srt], err[srt]

    def close(a):
        return np.append(a, a[0])

    th_p = np.deg2rad(np.append(psi, psi[0] + 360.0))

    # --- polar comparison -------------------------------------------------
    fig, ax = plt.subplots(figsize=(7, 7), subplot_kw={"projection": "polar"})
    ax.plot(np.deg2rad(np.append(ang, ang[0] + 360.0)), close(flx),
            color="green", lw=1.8, label="MP320 flux (digitized)")
    ax.plot(th_p, close(val), color="crimson", lw=1.5, ls="--", marker="o", ms=3,
            label="Geant4 primaries")
    ax.fill_between(th_p, close(np.clip(val - err, 0.0, None)), close(val + err),
                    color="crimson", alpha=0.2, label=r"Primaries $\pm 1\sigma$")
    ax.set_theta_zero_location("E")
    ax.set_theta_direction(1)
    ax.set_rgrids([1000, 2000, 3000], angle=0)
    ax.set_rlim(bottom=0)
    label_position = ax.get_rlabel_position()
    ax.text(np.radians(label_position + 10), ax.get_rmax() / 2.0, r"Flux [n/(cm$^2$ s)]",
            rotation=label_position, ha="center", va="center")
    ax.set_title("MP320 flux vs. simulated primaries", va="bottom")
    ax.legend(loc="upper right", bbox_to_anchor=(1.3, 1.1))
    fig.savefig(PLOTS_DIR / "flux_vs_primaries_polar.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    # --- same comparison on ordinary axes (easier to check bin by bin) -----
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(ang, flx, color="green", label="MP320 flux (digitized)")
    ax.errorbar(psi_r, prim_r, yerr=err_r, fmt="o", ms=4, capsize=2,
                color="crimson", label=rf"Geant4 primaries, $+{u_name}$ side")
    ax.errorbar(psi_l, prim_l, yerr=err_l, fmt="s", ms=4, capsize=2,
                color="darkorange", label=rf"Geant4 primaries, $-{u_name}$ side")
    ax.set_xlabel(rf"Angle in {AXIS}-{u_name} plane $\psi$ [deg]  (0 = +{u_name}, 90 = -{AXIS})")
    ax.set_ylabel(r"Flux [n/(cm$^2$ s)]")
    ax.set_xlim(0, 360)
    ax.set_xticks(np.arange(0, 361, 45))
    ax.set_ylim(bottom=0)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=3, fontsize=8)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "flux_vs_primaries_angle.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def save_flux_primary_comparison_all(flux_angles_deg, flux_values, theta_deg):
    """Same comparison as above, but using every primary (full statistics).

    The polar angle theta is unsigned, so it cannot say which side of the axis a
    primary went to.  Each theta bin is therefore drawn on both sides of the
    generator axis (psi = 90 - theta and psi = 90 + theta).  The primaries'
    curve is symmetric by construction, so this plot cannot show a left/right
    asymmetry; use the slice plots for that.
    """
    n_bins = int(round(180.0 / THETA_BIN_DEG))
    edges = np.linspace(0.0, 180.0, n_bins + 1)
    centers = 0.5 * (edges[:-1] + edges[1:])
    counts, _ = np.histogram(theta_deg, bins=edges)
    d_omega = 2.0 * np.pi * (np.cos(np.deg2rad(edges[:-1])) - np.cos(np.deg2rad(edges[1:])))

    order = np.argsort(flux_angles_deg)
    ang, flx = flux_angles_deg[order], flux_values[order]
    theta_fine, flux_right, flux_left, total_flux = fold_flux(ang, flx)

    scale = total_flux / len(theta_deg)
    prim = scale * counts / d_omega
    prim_err = scale * np.sqrt(counts) / d_omega

    def mirror(values):
        """Primaries vs theta -> full circle (plot angle in radians, closed loop)."""
        psi = np.concatenate([90.0 - centers, 90.0 + centers]) % 360.0
        vals = np.concatenate([values, values])
        srt = np.argsort(psi)
        psi, vals = psi[srt], vals[srt]
        return np.deg2rad(np.append(psi, psi[0] + 360.0)), np.append(vals, vals[0])

    # --- polar comparison -------------------------------------------------
    fig, ax = plt.subplots(figsize=(7, 7), subplot_kw={"projection": "polar"})
    ax.plot(np.deg2rad(np.append(ang, ang[0] + 360.0)), np.append(flx, flx[0]),
            color="green", lw=1.8, label="MP320 flux (digitized)")
    th_p, v_p = mirror(prim)
    _, lo = mirror(np.clip(prim - prim_err, 0.0, None))
    _, hi = mirror(prim + prim_err)
    ax.plot(th_p, v_p, color="crimson", lw=1.5, ls="--", label="Geant4 primaries (all)")
    ax.fill_between(th_p, lo, hi, color="crimson", alpha=0.2, label=r"Primaries $\pm 1\sigma$")
    ax.set_theta_zero_location("E")
    ax.set_theta_direction(1)
    ax.set_rgrids([1000, 2000, 3000], angle=0)
    ax.set_rlim(bottom=0)
    label_position = ax.get_rlabel_position()
    ax.text(np.radians(label_position + 10), ax.get_rmax() / 2.0, r"Flux [n/(cm$^2$ s)]",
            rotation=label_position, ha="center", va="center")
    ax.set_title("MP320 flux vs. simulated primaries (all primaries)", va="bottom")
    ax.legend(loc="upper right", bbox_to_anchor=(1.3, 1.1))
    fig.savefig(PLOTS_DIR / "flux_vs_primaries_polar_all.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    # --- same comparison against theta ------------------------------------
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(theta_fine, flux_right, color="green", label="MP320 flux, right half")
    ax.plot(theta_fine, flux_left, color="olive", ls=":", label="MP320 flux, left half")
    ax.errorbar(centers, prim, yerr=prim_err, fmt="o", ms=4, capsize=2,
                color="crimson", label="Geant4 primaries (all)")
    ax.set_xlabel(r"$\theta$ from generator axis [deg]")
    ax.set_ylabel(r"Flux [n/(cm$^2$ s)]")
    ax.set_xlim(0, 180)
    ax.set_ylim(bottom=0)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "flux_vs_primaries_theta_all.png", dpi=200)
    plt.close(fig)


def main():
    PLOTS_DIR.mkdir(exist_ok=True)

    flux_angles_deg, flux_values = load_flux_data(FLUX_FILE)
    plt.plot(flux_angles_deg, flux_values, linestyle='-')
    plt.xlabel("Flux-data angle [deg]")
    plt.ylabel("Flux")
    plt.title("Fluxdata")
    plt.savefig(PLOTS_DIR / "flux_theta_weight.png", dpi=200)
    plt.close()

    # Polar plot of flux data
    fig, ax = plt.subplots(figsize=(6, 6), subplot_kw={'projection': 'polar'})
    theta_rad_mp = np.deg2rad(flux_angles_deg)
    ax.plot(theta_rad_mp, flux_values, color='teal', lw=1.5)
    ax.set_title("Fluxdata Polar Plot")
    ax.set_rgrids([1000, 2000, 3000], angle=0)     # tick values, label position at 0 degrees
    label_position=ax.get_rlabel_position()
    ax.text(np.radians(label_position+10),ax.get_rmax()/2.,r'Flux [n/(cm$^2$ s)]',
            rotation=label_position,ha='center',va='center')
    fig.savefig(PLOTS_DIR / "flux_theta_weight_polar.png", dpi=200)
    plt.close(fig)

    
    rows = load_data(CSV_FILE)

    energies = np.array([row["kinetic_energy_MeV"] for row in rows], dtype=float)
    x = np.array([row["x_cm"] for row in rows], dtype=float)
    y = np.array([row["y_cm"] for row in rows], dtype=float)
    z = np.array([row["z_cm"] for row in rows], dtype=float)
    px = np.array([row["px_MeV_c"] for row in rows], dtype=float)
    py = np.array([row["py_MeV_c"] for row in rows], dtype=float)
    pz = np.array([row["pz_MeV_c"] for row in rows], dtype=float)
    particle_names = [row["particle_name"] for row in rows]
    event_counts = Counter(row["event_id"] for row in rows)

    save_histogram(
        energies,
        "Kinetic energy [MeV]",
        "Counts",
        "Primary particle energy distribution",
        "primary_energy.png",
    )

    save_histogram(
        list(event_counts.values()),
        "Particles per event",
        "Events",
        "Primary particles per event",
        "primary_particles_per_event.png",
    )

    save_position_scatter(x, y, "x [cm]", "y [cm]", "Primary particle x-y positions", "primary_xy.png")
    save_position_scatter(y, x, "y [cm]", "x [cm]", "Primary particle y-x positions", "primary_yx.png")
    save_position_scatter(x, z, "x [cm]", "z [cm]", "Primary particle x-z positions", "primary_xz.png")
    save_position_scatter(y, z, "y [cm]", "z [cm]", "Primary particle y-z positions", "primary_yz.png")

    unique_particles, counts = np.unique(particle_names, return_counts=True)
    print("Primary particle counts:")
    for particle, count in zip(unique_particles, counts):
        print(f"  {particle}: {int(count)} primaries")


    momentum_magnitude = np.sqrt(px**2 + py**2 + pz**2)
    theta_rad = np.arccos(np.clip(-px / momentum_magnitude, -1.0, 1.0))
    theta_deg = np.rad2deg(theta_rad)

    # Compare the simulated emission angles with the MP320 flux data
    # (angles measured from the GPS generator axis, see AXIS at the top)
    save_flux_primary_comparison(flux_angles_deg, flux_values, px, py, pz)
    axial = axis_components(px, py, pz)[0]
    theta_axis_deg = np.rad2deg(np.arccos(np.clip(axial / momentum_magnitude, -1.0, 1.0)))
    save_flux_primary_comparison_all(flux_angles_deg, flux_values, theta_axis_deg)

    # Get aximuthal angles around z axis
    phi_deg = np.rad2deg(np.arctan2(py, px))
    phi_deg = np.where(phi_deg < 0, phi_deg + 360.0, phi_deg)

    # Convert azimuthal angles to radians for the polar plot
    phi_rad = np.deg2rad(phi_deg)

    save_histogram(
        momentum_magnitude,
        "|p| [MeV/c]",
        "Counts",
        "Primary particle momentum magnitude",
        "primary_momentum_magnitude.png",
    )

    # Plot the polar-angle distribution of primary particles
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.hist(theta_deg, bins=40, color="darkorchid", edgecolor="black")
    ax.set_xlabel(r"$\theta$ from $-x$ [deg]")
    ax.set_ylabel("Number of primaries")
    ax.set_title("Primary particle polar-angle distribution")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "primary_theta_distribution.png", dpi=200)
    plt.close(fig)

    theta_edges_deg = np.linspace(0.0, 180.0, 41)
    theta_counts, _ = np.histogram(theta_deg, bins=theta_edges_deg)
    theta_centers_rad = np.deg2rad((theta_edges_deg[:-1] + theta_edges_deg[1:]) / 2.0)
    theta_width_rad = np.diff(np.deg2rad(theta_edges_deg))

    fig, ax = plt.subplots(
        1,
        1,
        figsize=(6, 6),
        subplot_kw={'projection': 'polar'},
        layout='constrained',
    )
    ax.bar(
        theta_centers_rad,
        theta_counts,
        width=theta_width_rad,
        color="teal",
        edgecolor="black",
        alpha=0.85,
    )
    ax.set_thetamin(0)
    ax.set_thetamax(180)
    ax.set_theta_zero_location("E")
    ax.set_theta_direction(1)
    ax.set_xlabel(r"$\theta$ [deg]")
    ax.set_ylabel("Number of primaries")
    ax.grid(True)
    ax.set_title("Primary particle polar-angle distribution", va='bottom')
    fig.savefig(PLOTS_DIR / "primary_polar_distribution.png", dpi=200)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    for axis, values, label in zip(
        axes,
        (px, py, pz),
        ("p_x [MeV/c]", "p_y [MeV/c]", "p_z [MeV/c]"),
    ):
        axis.hist(values, bins=40, color="crimson", edgecolor="black")
        axis.set_xlabel(label)
        axis.set_ylabel("Counts")
        axis.set_title(f"Primary particle {label}")
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "primary_momentum_components.png", dpi=200)
    plt.close(fig)

    # Full-circle azimuthal-angle distribution of primary particles
    phi_edges_deg = np.linspace(0.0, 360.0, 41)
    phi_counts, _ = np.histogram(phi_deg, bins=phi_edges_deg)
    phi_centers_rad = np.deg2rad((phi_edges_deg[:-1] + phi_edges_deg[1:]) / 2.0)
    phi_width_rad = np.diff(np.deg2rad(phi_edges_deg))

    fig, ax = plt.subplots(figsize=(6, 6), subplot_kw={'projection': 'polar'})
    ax.bar(
        phi_centers_rad,
        phi_counts,
        width=phi_width_rad,
        color="darkorchid",
        edgecolor="black",
        alpha=0.85,
    )
    ax.set_theta_zero_location("E")
    ax.set_theta_direction(1)
    ax.set_title("Primary particle azimuthal-angle distribution", va='bottom')
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "primary_phi_distribution.png", dpi=200)
    plt.close(fig)

    print(f"Saved {len(rows)} primary particles to {PLOTS_DIR}")
    

if __name__ == "__main__":
    main()