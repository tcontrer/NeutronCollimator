## ********************************************************************
## * Author: Taylor Contreras (heavily based off existing code by     *
## *                           Andrew Sutton)                         *
## * Date: 2026-09-12                                                 *
## * Description: Writes a file for use as input to text gen          *
## ********************************************************************

# Each event contains a header line and a list of particles
# Header contains two values: the event number (largely ignored)
#                             the number of particles in the event
# Particle lines contain 15 values
#   1) status code (set to 1 otherwise particle is ignored)
#   2) particle pdg code
#   3) idx of this particle's 1st mother (0 means no mother)
#   4) idx of this particle's 2nd mother (0 means no mother)
#   5) idx of this particle's 1st daughter (0 means no daughter)
#   6) idx of this particle's 2nd daughter (0 means no daughter)
#   7) x component of momentum (GeV/c)
#   8) y component of momentum (GeV/c)
#   9) z component of momentum (GeV/c)
#  10) energy (GeV)
#  11) mass (GeV)
#  12) x value of initial position
#  13) y value of initial position
#  14) z value of initial position
#  15) time of particle production relative to event start 
import argparse
import csv
import math
import os
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
from typing import Tuple

# Constants
baseYield = 1e8 #n/s
mass = 0.93956
minKE = 0.0133
maxKE = 0.0148

def load_flux_data(filename='Fluxdata_P385.csv'):
    angles = []
    fluxes = []
    with open(filename, newline='') as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            angles.append(float(row['angle']))
            fluxes.append(float(row['flux']))
    return angles, fluxes


#--------------------------------------------------------------------------
# general integral using trapezoids
#--------------------------------------------------------------------------
def integrate(xs, ys, x1, x2, step):
    integral = 0
    idx = 0
    prevX = 0
    prevY = 0
    for x in np.arange(x1, x2+step, step):
        y = np.interp(x, xs, ys)
        if (idx != 0):
            avgY  = (y + prevY) / 2
            xDiff = x - prevX
            integral += avgY * xDiff

        prevX = x
        prevY = y
        idx += 1

    return integral

#--------------------------------------------------------------------------
# Calculate yield over given aperture angle
# returns: yield percentage, pdf and associated angles over that aperture 
#--------------------------------------------------------------------------
def calcGeomYield(aperture):
    # Load the flux data
    angles, fluxes = load_flux_data("Fluxdata_P385.csv")

    # Integrate the full range
    totIntegral = integrate(angles, fluxes, 0, 360, 0.5)

    halfAperture = aperture / 2.
    apIntegral = integrate(angles, fluxes, 0, halfAperture, 0.5)
    apIntegral += integrate(angles, fluxes, 360 - halfAperture, 360, 0.5)

    print("calcGeomYield: Total integral   ", totIntegral)
    print("calcGeomYield: Aperture integral", apIntegral)

    apFluxes = []
    apAngles = []
    apTotal = 0
    step = 0.25
    for angle in np.arange(0, halfAperture+step, step):
        flux = np.interp(angle, angles, fluxes)
        apFluxes.append(flux)
        apAngles.append(angle)
        apTotal += flux
    pdf = [flux / apTotal for flux in apFluxes]
    return apIntegral / totIntegral, pdf, apAngles

#--------------------------------------------------------------------------
# Calculate the yield based on the current and voltage settings
#--------------------------------------------------------------------------
def calcSetYield(volt, curr, thermo=True):
    coefs = { 20 : [-2.121e7,  1.126e6, -2.099e4,  1.946e2],
              40 : [ 5.371e7, -2.960e6,  4.797e4, -9.891e1],
              60 : [ 8.056e7, -4.439e6,  7.196e4, -1.484e2]
             }

    setYield = 0
    volt2 = volt*volt
    volt3 = volt*volt*volt
    if curr in coefs:
        setYield = (coefs[curr][0]      + coefs[curr][1]*volt +
                    coefs[curr][2]*volt2 + coefs[curr][3]*volt3)
    elif curr < 40:
        yield20= (coefs[20][0]      + coefs[20][1]*volt +
                  coefs[20][2]*volt2 + coefs[20][3]*volt3)
        yield40= (coefs[40][0]      + coefs[40][1]*volt +
                  coefs[40][2]*volt2 + coefs[40][3]*volt3)
        setYield = yield20 + (yield40 - yield20) * (curr - 20) / 20
    elif curr > 40:
        yield40= (coefs[40][0]      + coefs[40][1]*volt +
                  coefs[40][2]*volt2 + coefs[40][3]*volt3)
        yield60= (coefs[60][0]      + coefs[60][1]*volt +
                  coefs[60][2]*volt2 + coefs[60][3]*volt3)
        setYield = yield40 + (yield60 - yield40) * (curr - 40) / 20

    # Magic number 77% for P385 generator
    # Scaling factor to achieve 1e8 at 90 kV and 50 uA
    # For the MP320 this would be 91% (1e8 at 80 kV and 60 uA)
    if thermo:
        return setYield*0.771
    else:
        return setYield

#--------------------------------------------------------------------------
# Calculate pulse width 
#--------------------------------------------------------------------------
def calcPulseWidth(pulseRate, dutyFactor):
    secPerPulse = 1. / pulseRate
    pulseWidth = secPerPulse * dutyFactor / 100.

    if (pulseWidth*1e6 < 5.):
        print('  !Minimum pulse width is 5 us!  ')
        pulseWidth = 5e-6
    
    return pulseWidth

#--------------------------------------------------------------------------
# Sample the a particle within the pulse width time and aperture
# returns: a list containing the 15 values for a particle as per the header
#--------------------------------------------------------------------------
def sample(pulseWidth, pdf, angles, onSide):
    partVals = [1, 2112, 0, 0, 0, 0] # defaults for 1-6
    KE = np.random.uniform(minKE, maxKE) 
    energy = KE + mass
    momentum = math.sqrt(energy*energy - mass*mass)

    # Randomly sample the polar angle from the pdf
    # and the azimuthal angle uniformly around 2pi
    theta = np.random.choice(angles, size=1, p=pdf)
    phi = np.random.uniform(0, 2 * math.pi)
    
    pz  = math.cos(theta[0]*math.pi/180) 
    px  = math.sqrt(1-pz*pz) * math.cos(phi) 
    py  = math.sqrt(1-pz*pz) * math.sin(phi)

    # Multiply by momentum
    px *= momentum
    py *= momentum
    pz *= momentum

    # Randomly sample the time within the pulseWidth (need to convert to ns)
    time = np.random.uniform(0, pulseWidth*1e3)

    # Set position. Default is center front face of the detector
    x = 0.
    y = 0.
    z = 0.
    
    # Move things over to the side if necessary
    # This entails rotating by 90 degrees about the y axis
    if onSide:
        px = -pz
        py = py
        pz = px

        # Approximate midpoint of active ND along the west side
        x = 215.
        y = -143.
        z = 830.
    
    # Append the things
    partVals.extend([px, py, pz, energy, mass, x, y, z, time])

    return partVals


def sample_particle_with_cylinder_obstruction(
    r: float,
    d: float,
    D: float,
    n_samples: int = 1,
    random_seed: int = None
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Sample particle positions and momenta from an isotropic point source,
    accounting for a hollow cylindrical obstruction between source and measurement point.
    
    The point source is at the origin, and particles are measured at distance r.
    A hollow cylinder with inner diameter d and outer diameter D blocks certain trajectories.
    The cylinder axis is assumed to be along the z-axis.
    
    Parameters
    ----------
    r : float
        Distance from source to measurement point (radius of measurement sphere)
    d : float
        Inner diameter of hollow cylinder obstruction
    D : float
        Outer diameter of hollow cylinder obstruction
    n_samples : int, optional
        Number of particle samples to generate (default: 1)
    random_seed : int, optional
        Random seed for reproducibility (default: None)
    
    Returns
    -------
    positions : np.ndarray
        Shape (n_samples, 3) - Positions at distance r from source
    momenta : np.ndarray
        Shape (n_samples, 3) - Momentum directions (normalized to unit vectors)
    blocked : np.ndarray
        Shape (n_samples,) - Boolean array indicating if trajectory is blocked by cylinder
    
    Notes
    -----
    - Particles are emitted isotropically from the origin
    - The measurement sphere has radius r centered at the origin
    - The cylinder axis is along z, with radii r_inner = d/2, r_outer = D/2
    - Particles whose straight-line trajectory passes through the cylinder are rejected
    """
    
    if random_seed is not None:
        np.random.seed(random_seed)
    
    if r <= 0 or d <= 0 or D <= 0 or d >= D:
        raise ValueError("Invalid parameters: r > 0, d > 0, D > 0, d < D required")
    
    r_inner = d / 2.0
    r_outer = D / 2.0
    
    positions = []
    momenta = []
    blocked = []
    
    samples_generated = 0
    max_attempts = n_samples * 100  # Safety limit to avoid infinite loop
    attempts = 0
    
    while samples_generated < n_samples and attempts < max_attempts:
        attempts += 1
        
        # Sample isotropic direction for particle emission
        # Using standard spherical coordinate sampling
        theta = np.arccos(2 * np.random.uniform() - 1)  # Polar angle
        phi = 2 * np.pi * np.random.uniform()             # Azimuthal angle
        
        # Direction vector (normalized)
        direction = np.array([
            np.sin(theta) * np.cos(phi),
            np.sin(theta) * np.sin(phi),
            np.cos(theta)
        ])
        
        # Position at distance r from source along this direction
        position = r * direction
        
        # Check if this trajectory is blocked by the hollow cylinder
        # The trajectory is a line from origin in direction 'direction'
        # We need the closest distance from this line to the z-axis
        
        if is_trajectory_blocked(direction, r_inner, r_outer):
            blocked.append(True)
        else:
            blocked.append(False)
        
        positions.append(position)
        momenta.append(direction)
        samples_generated += 1
    
    if samples_generated < n_samples:
        raise RuntimeError(
            f"Could not generate {n_samples} samples within {max_attempts} attempts. "
            f"Only generated {samples_generated}. The cylinder obstruction may be too large."
        )
    
    return np.array(positions), np.array(momenta), np.array(blocked)


def is_trajectory_blocked(direction: np.ndarray, r_inner: float, r_outer: float) -> bool:
    """
    Determine if a particle trajectory from the origin is blocked by a hollow cylinder.
    
    The cylinder is centered on the z-axis with inner radius r_inner and outer radius r_outer.
    
    Parameters
    ----------
    direction : np.ndarray
        Unit direction vector of particle trajectory
    r_inner : float
        Inner radius of hollow cylinder
    r_outer : float
        Outer radius of hollow cylinder
    
    Returns
    -------
    blocked : bool
        True if trajectory is blocked by the cylinder, False otherwise
    """
    
    # The trajectory is a ray from origin: point(t) = t * direction, t >= 0
    # The cylinder is: r_inner <= sqrt(x^2 + y^2) <= r_outer, all z
    
    # Closest distance from z-axis to the line through origin with direction 'direction'
    # For a line through origin with direction d, the distance to z-axis is:
    # distance = sqrt((d.x)^2 + (d.y)^2) * infinity if we only consider the direction
    # But we need the minimum distance along the actual ray
    
    # The perpendicular distance from the z-axis to the line is:
    # d_perp = |direction × z_hat| = sqrt(direction.x^2 + direction.y^2)
    
    d_perp = np.sqrt(direction[0]**2 + direction[1]**2)
    
    # The trajectory is blocked if it passes through the hollow cylinder region
    # i.e., if the ray intersects the annulus r_inner <= rho <= r_outer (where rho is distance from z-axis)
    print(f"Direction: {direction}, Perpendicular distance to z-axis: {d_perp:.6f}, Blocked region: [{r_inner:.6f}, {r_outer:.6f}]")
    if r_inner <= d_perp <= r_outer:
        return True
    
    return False


# Example usage and testing
def test_sampling_with_cylinder_obstruction():
    # Parameters
    measurement_distance = 10.0      # r = 10 cm
    inner_diameter = 2.0             # d = 2 cm
    outer_diameter = 4.0             # D = 4 cm
    n_samples = 1000
    
    # Sample particles
    positions, momenta, blocked = sample_particle_with_cylinder_obstruction(
        r=measurement_distance,
        d=inner_diameter,
        D=outer_diameter,
        n_samples=n_samples,
        random_seed=42
    )
    
    print(f"Generated {len(positions)} particle samples")
    print(f"\nFirst 5 positions (distance from origin):")
    for i in range(min(5, len(positions))):
        dist = np.linalg.norm(positions[i])
        print(f"  Sample {i}: {dist:.6f} (should be ~{measurement_distance})")
    
    print(f"\nFirst 5 momenta (normalized directions):")
    for i in range(min(5, len(momenta))):
        norm = np.linalg.norm(momenta[i])
        print(f"  Sample {i}: norm = {norm:.6f} (should be 1.0)")
    
    # Verify perpendicular distances don't fall in blocked region
    r_inner = inner_diameter / 2
    r_outer = outer_diameter / 2
    
    perp_distances = np.sqrt(momenta[:, 0]**2 + momenta[:, 1]**2)
    blocked_count = np.sum((perp_distances >= r_inner) & (perp_distances <= r_outer))
    
    print(f"\nNon blocked trajectories that should be blocked: {blocked_count} (should be 0)")
    print(f"Perpendicular distance range: [{perp_distances.min():.4f}, {perp_distances.max():.4f}]")
    print(f"Blocked region: [{r_inner:.4f}, {r_outer:.4f}]")
    print(f" Total blocked trajectories: {np.sum(blocked)}")

    return


def plot_trajectories(
    r: float,
    d: float,
    D: float,
    n_samples: int = 500,
    random_seed: int = 42,
    figsize: tuple = (14, 6)
) -> None:
    """
    Plot particle trajectories from source to measurement sphere in x-y and y-z planes.
    
    Parameters
    ----------
    r : float
        Distance from source to measurement point
    d : float
        Inner diameter of hollow cylinder obstruction
    D : float
        Outer diameter of hollow cylinder obstruction
    n_samples : int, optional
        Number of particle samples to plot (default: 500)
    random_seed : int, optional
        Random seed for reproducibility (default: 42)
    figsize : tuple, optional
        Figure size (width, height) in inches (default: (14, 6))
    """
    
    # Generate particle samples
    positions, momenta, blocked = sample_particle_with_cylinder_obstruction(
        r=r,
        d=d,
        D=D,
        n_samples=n_samples,
        random_seed=random_seed
    )
    
    r_inner = d / 2
    r_outer = D / 2
    
    # Create figure with two subplots
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=figsize)
    
    # ============ X-Y Plane ============
    # Plot origin
    ax1.plot(0, 0, 'r*', markersize=15, label='Source', zorder=5)
    
    # Plot trajectories (lines from origin to measurement points)
    for i in range(len(positions)):
        x_coords = [0, positions[i, 0]]
        y_coords = [0, positions[i, 1]]
        ax1.plot(x_coords, y_coords, 'b-', alpha=0.1, linewidth=0.5)

    # Blocked trajectories in red
    positions_blocked = positions[blocked]
    positions_unblocked = positions[~blocked]

    print(f"Blocked = f{blocked}")
    print(f"Total samples: {len(positions)}, Blocked: {len(positions_blocked)}, Unblocked: {len(positions_unblocked)}")
    
    # Plot measurement points
    ax1.scatter(positions_unblocked[:, 0], positions[:, 1], c='green', s=20, alpha=0.5, label='Unblocked measurement points')
    ax1.scatter(positions_blocked[:, 0], positions_blocked[:, 1], c='red', s=20, alpha=0.5, label='Blocked measurement points')
    
    # Draw obstruction cylinder cross-section (circle in x-y plane)
    outer_circle = Circle((0, 0), r_outer, fill=False, edgecolor='red', 
                          linewidth=2, linestyle='--', label=f'Outer boundary (D={D})')
    inner_circle = Circle((0, 0), r_inner, fill=False, edgecolor='orange', 
                          linewidth=2, linestyle='--', label=f'Inner boundary (d={d})')
    ax1.add_patch(outer_circle)
    ax1.add_patch(inner_circle)
    
    # Shade the blocked region
    theta = np.linspace(0, 2*np.pi, 100)
    outer_x = r_outer * np.cos(theta)
    outer_y = r_outer * np.sin(theta)
    inner_x = r_inner * np.cos(theta)
    inner_y = r_inner * np.sin(theta)
    ax1.fill(outer_x, outer_y, color='red', alpha=0.1, label='Blocked region')
    ax1.fill(inner_x, inner_y, color='white', alpha=1)
    
    # Draw measurement sphere boundary
    measurement_circle = Circle((0, 0), r, fill=False, edgecolor='green', 
                                linewidth=1.5, linestyle=':', label=f'Measurement sphere (r={r})')
    ax1.add_patch(measurement_circle)
    
    ax1.set_xlabel('x (cm)', fontsize=12)
    ax1.set_ylabel('y (cm)', fontsize=12)
    ax1.set_title('Particle Trajectories - X-Y Plane', fontsize=14, fontweight='bold')
    ax1.set_aspect('equal')
    ax1.grid(True, alpha=0.3)
    ax1.legend(loc='upper right', fontsize=9)
    ax1.set_xlim(-r*1.1, r*1.1)
    ax1.set_ylim(-r*1.1, r*1.1)
    
    # ============ Y-Z Plane ============
    # Plot origin
    ax2.plot(0, 0, 'r*', markersize=15, label='Source', zorder=5)
    
    # Plot trajectories (lines from origin to measurement points)
    for i in range(len(positions)):
        y_coords = [0, positions[i, 1]]
        z_coords = [0, positions[i, 2]]
        ax2.plot(y_coords, z_coords, 'b-', alpha=0.1, linewidth=0.5)
    
    # Plot measurement points
    ax2.scatter(positions_unblocked[:, 1], positions[:, 2], c='green', s=20, alpha=0.5, label='Unblocked measurement points')
    ax2.scatter(positions_blocked[:, 1], positions_blocked[:, 2], c='red', s=20, alpha=0.5, label='Blocked measurement points')
    
    # Draw obstruction cylinder side view (rectangle in y-z plane)
    # In y-z plane, the cylinder appears as two vertical lines at y = ±r_inner and y = ±r_outer
    ax2.axvline(x=r_inner, color='orange', linewidth=2, linestyle='--', label=f'Inner boundary (d={d})')
    ax2.axvline(x=-r_inner, color='orange', linewidth=2, linestyle='--')
    ax2.axvline(x=r_outer, color='red', linewidth=2, linestyle='--', label=f'Outer boundary (D={D})')
    ax2.axvline(x=-r_outer, color='red', linewidth=2, linestyle='--')
    
    # Shade the blocked region
    ax2.axvspan(-r_outer, -r_inner, alpha=0.1, color='red', label='Blocked region')
    ax2.axvspan(r_inner, r_outer, alpha=0.1, color='red')
    
    # Draw measurement sphere boundary
    measurement_circle_yz = Circle((0, 0), r, fill=False, edgecolor='green', 
                                   linewidth=1.5, linestyle=':', label=f'Measurement sphere (r={r})')
    ax2.add_patch(measurement_circle_yz)
    
    ax2.set_xlabel('y (cm)', fontsize=12)
    ax2.set_ylabel('z (cm)', fontsize=12)
    ax2.set_title('Particle Trajectories - Y-Z Plane', fontsize=14, fontweight='bold')
    ax2.set_aspect('equal')
    ax2.grid(True, alpha=0.3)
    ax2.legend(loc='upper right', fontsize=9)
    ax2.set_xlim(-r*1.1, r*1.1)
    ax2.set_ylim(-r*1.1, r*1.1)
    
    plt.tight_layout()
    plt.savefig('particle_trajectories.png', dpi=300, bbox_inches='tight')
    print("Plot saved as 'particle_trajectories.png'")
    #plt.show()
    plt.savefig('particle_trajectories.pdf', dpi=300, bbox_inches='tight')

    return



def create_jobtextgen_config(input_filename, template_path=None, output_dir=None, subrun_number=1):
    """
    Create a job FCL file based on the base template with the input filename
    replaced by the requested filename and the generated config named after it.

    Parameters
    ----------
    input_filename : str
        Name of the input file to use in the generated FCL.
    template_path : str or Path, optional
        Path to the base FCL template. Defaults to jobtextgen_base.fcl next to
        this script.
    output_dir : str or Path, optional
        Directory to write the generated FCL into. Defaults to the directory of
        the template.
    subrun_number : int, optional
        Subrun number to use for the generated FCL. Defaults to 1.

    Returns
    -------
    Path
        Path to the generated FCL file.
    """
    if template_path is None:
        print('Using default template path: jobtextgen_base.fcl')
        template_path = Path(__file__).resolve().with_name('jobtextgen_base.fcl')
    else:
        template_path = Path(template_path)

    if output_dir is None:
        print('Using default output directory: %s' % template_path.parent)
        output_dir = template_path.parent
    else:
        output_dir = Path(output_dir)

    input_name = Path(str(input_filename)).name
    stem = Path(input_name).stem
    config_name = f'jobtextgen_{stem}.fcl'
    config_path = output_dir / config_name

    template_text = template_path.read_text()
    # Replace the last line with the new input filename
    updated_text = template_text.rstrip().rsplit('\n', 1)[0] + f'\nphysics.producers.generator.InputFileName:    "{input_filename}"\n'

    # Find the first line with the text 'firstSubRun:' and replace it with the new subrun number
    subrun_line = [line for line in template_text.split('\n') if 'firstSubRun:' in line]
    if subrun_line:
        updated_text = updated_text.replace(subrun_line[0], subrun_line[0].replace('  firstSubRun: 1           # Subrun number to use for this file', f'  firstSubRun: {subrun_number}           # Subrun number to use for this file'))

    output_dir.mkdir(parents=True, exist_ok=True)
    config_path.write_text(updated_text)

    print(f'Created job FCL: {config_path}')
    return config_path


def parse_args():
    parser = argparse.ArgumentParser(description='Produce text gen input file')
    parser.add_argument('--nneutrons', help='How many total neutrons to produce', type=float, default=100)
    parser.add_argument('--rate', help='Pulse rate in Hz', choices=range(250,20001), type=int, metavar='[250-20000]', default=250)
    parser.add_argument('--dutyfactor', help='Duty factor percentage', choices=range(5,101), type=int, metavar='[5-100]', default=5)
    parser.add_argument('--aperture', help='Aperture opening angle', choices=range(0,361), type=int, metavar='[0,360]', default=18)
    parser.add_argument('--voltage', help='Accelerating voltage (kV)', choices=range(40,131), type=int, metavar='[40,90]', default=80)
    parser.add_argument('--current', help='Beam current (uA)', choices=range(20,71), type=int, metavar='[20,70]', default=60)
    parser.add_argument('--on_side', action='store_true', help='Place the source on the side of the detector.')
    parser.add_argument('--njobs', help='Split the output into this many separate files', type=int, default=1)
    parser.add_argument('--baseoutdir', '--base-output-dir', dest='baseoutdir', default='.', help='Lower level base directory for input and output files')
    parser.add_argument('--outdir', '--output-dir', dest='outdir', default='.', help='Directory where the output text files should be written')
    parser.add_argument('--outdir_fcl', '--output-dir-fcl', dest='outdir_fcl', default='.', help='Directory where the output FCL files should be written')
    return parser.parse_args()


def build_output_filename(args, job_index=None):
    filename = ('textgen.%dHz.df%d.ap%d.v%d.c%d.front.n%.0e.txt' % (args.rate, args.dutyfactor, args.aperture, args.voltage, args.current, args.nneutrons))
    if args.on_side:
        filename = ('textgen.%dHz.df%d.ap%d.v%d.c%d.n%.0e.side.txt' % (args.rate, args.dutyfactor, args.aperture, args.voltage, args.current, args.nneutrons))

    if job_index is None:
        root, ext = os.path.splitext(filename)
        return os.path.join(args.outdir, '%s%s' % (root, ext))

    root, ext = os.path.splitext(filename)
    return os.path.join(args.outdir, '%s.job%02d%s' % (root, job_index, ext))


#--------------------------------------------------------------------------
# Create one textgen input file based on the command line arguments
#--------------------------------------------------------------------------
def ProduceTextgenFiles(args=None, njobs=1):
    if args is None:
        args = parse_args()

    if njobs is None:
        njobs = getattr(args, 'njobs', 1)

    if njobs < 1:
        raise ValueError('njobs must be at least 1')

    # Run all the base calculations for the settings
    geomYield, pdf, angles = calcGeomYield(args.aperture)
    setYield = calcSetYield(args.voltage, args.current)
    pulseWidth = calcPulseWidth(args.rate, args.dutyfactor)
    nPerPulse = pulseWidth * geomYield * setYield

    print('A pulse rate of %d, duty factor of %d%%, aperture of %d degrees, voltage of %d kV, and current of %d uA'
          %(args.rate, args.dutyfactor, args.aperture, args.voltage, args.current))
    print('Gives a pulse width of %.1f us, total yield of %.2e n/s, and %.0f +-%.2f neutrons per pulse'
          %(pulseWidth*1e6, setYield, nPerPulse, nPerPulse*0.25))
    print('To produce %i neutrons requires ~%i pulses'
          %(args.nneutrons, round(args.nneutrons/nPerPulse)))

    filenames = []
    if njobs == 1:
        filenames.append(build_output_filename(args))
    else:
        filenames = [build_output_filename(args, job_index=i) for i in range(njobs)]

    print('Sampling neutrons produced with a polar angle between %.2f and %.2f degrees'
          % (min(angles), max(angles)))

    file_handles = []
    try:
        for filename in filenames:
            file_handles.append(open(filename, 'w'))

        evt = 0
        nneutrons = 0
        evt_per_file = [0] * len(file_handles)
        while nneutrons < args.nneutrons:
            nInPulse = -1
            while nInPulse < 0:
                nInPulse = round(np.random.normal(nPerPulse, nPerPulse*0.25))

            file_index = evt % len(file_handles)
            file_handle = file_handles[file_index]
            file_handle.write('%i %i\n' % (evt_per_file[file_index], nInPulse))

            for _ in range(nInPulse):
                partInfo = sample(pulseWidth*1e6, pdf, angles, args.on_side)
                for idx, val in enumerate(partInfo):
                    if idx in range(0,6):
                        file_handle.write('%i ' % (val))
                    elif idx in range(6, 14):
                        file_handle.write('%.5f ' % (val))
                    else:
                        file_handle.write('%.5f' % (val))

                file_handle.write('\n')

            nneutrons += nInPulse
            evt += 1
            evt_per_file[file_index] += 1
    finally:
        for handle in file_handles:
            handle.close()

    if njobs > 1:
        print('Wrote output to %d files: %s' % (njobs, ', '.join(filenames)))

    return filenames


def ProduceTextgenFile(args=None):
    return ProduceTextgenFiles(args=args, njobs=getattr(args, 'njobs', 1) if args is not None else 1)


def CreateFCLsPerTextgenFile(args=None, filenames=None):
    if args is None:
        args = parse_args()

    if filenames is None:
        filenames = ProduceTextgenFiles(args=args, njobs=getattr(args, 'njobs', 1))

    fcls = []
    subrun_number = 1
    for filename in filenames:
        # append the base output directory and "txt" subdirectory to the filename
        filename = "$SRT_PRIVATE_CONTEXT/" + os.path.join(args.baseoutdir, "txt", os.path.basename(filename))

        fcls.append(create_jobtextgen_config(input_filename=filename, output_dir=args.outdir_fcl, subrun_number=subrun_number))
        subrun_number += 1

    return fcls

def PlotRemetti_vs_Thermo_yield():
    """ 
    Plot the yield vs voltage for Remetti data given in calcSetYield compared to the 
    estimated Thermo yield using the Thermo estimate at 90 kV and 60 uA as a reference point. 
    """

    voltages = np.arange(40, 80, 1)
    currents = [20, 40, 60]
    thermo_yield_90kV_60uA = 1e8 # Given in Thermofisher P385 manual for 90 kV and 50 uA
    thermo_to_remetti_ratio = thermo_yield_90kV_60uA / calcSetYield(90, 50, thermo=False)
    print(f"Thermo to Remetti ratio at 90 kV and 60 uA: {thermo_to_remetti_ratio:.4f}")

    colors = ['blue', 'orange', 'green']
    plt.figure(figsize=(10, 6))
    for i, curr in enumerate(currents):
        plt.plot(voltages, [calcSetYield(v, curr, thermo=False) for v in voltages], '-', label=f'Remetti Data (Current: {curr} uA)', color=colors[i])
        plt.plot(voltages, [calcSetYield(v, curr, thermo=True) for v in voltages], '--', label=f'Thermo Estimate (Current: {curr} uA)', color=colors[i])

    # Increase the size of text in the plot
    plt.xticks(fontsize=12)
    plt.yticks(fontsize=12)
    plt.title('Yield vs Voltage: Remetti Data vs Thermo Estimate', fontsize=14, fontweight='bold')
    plt.xlabel('Voltage (kV)', fontsize=12)
    plt.ylabel('Yield (n/s)', fontsize=12)
    #plt.yscale('log')
    plt.grid(True)
    plt.legend(fontsize=12)
    plt.tight_layout()
    plt.savefig('yield_comparison_remetti_thermo.png', dpi=300)

def main():
    args = parse_args()
    #ProduceTextgenFile(args)
    #CreateFCLsPerTextgenFile(args)
    PlotRemetti_vs_Thermo_yield()


if __name__ == '__main__':
    main()

