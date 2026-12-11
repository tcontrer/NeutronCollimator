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
PLOTS_DIR = BASE_DIR / "plots_primaries"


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
    ax.set_title("Fluxdata_P385: theta vs weight")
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


def main():
    PLOTS_DIR.mkdir(exist_ok=True)

    flux_angles_deg, flux_values = load_flux_data(BASE_DIR / "Fluxdata_P385.csv")
    theta_bins = np.linspace(0.0, 180.0, 181)
    theta_centers = 0.5 * (theta_bins[:-1] + theta_bins[1:])
    flux_interp = np.interp(theta_centers, flux_angles_deg, flux_values)
    weights = flux_interp * np.sin(np.radians(theta_centers))
    save_flux_theta_weight_histogram(theta_centers, weights, "flux_theta_weight.png")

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
    theta_rad = np.arccos(np.clip(pz / momentum_magnitude, -1.0, 1.0))
    theta_deg = 90 - np.rad2deg(theta_rad) # convert to NOvA units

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
    ax.set_xlabel(r"$\theta$ [deg]")
    ax.set_ylabel("Number of primaries")
    ax.set_title("Primary particle polar-angle distribution")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(PLOTS_DIR / "primary_theta_distribution.png", dpi=200)
    plt.close(fig)


    r = np.arange(0, 2, 0.01)
    theta = 2 * np.pi * r

    fig, ax = plt.subplots(1, 1, figsize=(5, 5), subplot_kw={'projection': 'polar'},
                            layout='constrained')
    #ax.plot(theta_rad, momentum_magnitude, color='teal', lw=1.5)
    ax.hist(theta_rad, bins=40, color="teal", edgecolor="black")
    #ax.set_rmax(2)
    #ax.set_rticks([0.5, 1, 1.5, 2])  # Fewer radial ticks
    ax.set_rlabel_position(-22.5)  # Move radial labels away from plotted line
    ax.set_rscale('log')
    ax.grid(True)
    ax.set_title("A line plot on a polar axis", va='bottom')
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

    print(f"Saved {len(rows)} primary particles to {PLOTS_DIR}")


if __name__ == "__main__":
    main()

