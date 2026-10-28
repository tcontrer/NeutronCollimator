//
// ********************************************************************
// * Author: Taylor Contreras                                         *
// * Date: 2026-09-12                                                 *
// * Description: Detector construction for the NeutronCollimator     *
// * simulation.                                                      *
// ********************************************************************
//
/// \file DetectorConstruction.cc
/// \brief Implementation of the NeutronColl::DetectorConstruction class

#include "DetectorConstruction.hh"

#include "G4Box.hh"
#include "G4Cons.hh"
#include "G4LogicalVolume.hh"
#include "G4NistManager.hh"
#include "G4PVPlacement.hh"
#include "G4SystemOfUnits.hh"
#include "G4Trd.hh"
#include "G4UnionSolid.hh"
#include "G4SubtractionSolid.hh"
#include "G4VisAttributes.hh"
#include "G4Colour.hh"

namespace NeutronColl
{

//....oooOO0OOooo........oooOO0OOooo........oooOO0OOooo........oooOO0OOooo......

G4VPhysicalVolume* DetectorConstruction::Construct()
{
  // Get nist material manager
  G4NistManager* nist = G4NistManager::Instance();

  // Envelope parameters
  //
  G4double env_sizeXY = 20 * m, env_sizeZ = 20 * m;
  G4Material* env_mat = nist->FindOrBuildMaterial("G4_AIR");

  // Option to switch on/off checking of volumes overlaps
  //
  G4bool checkOverlaps = true;

  //
  // Position of DTG relative to NOvA detector
  //
  G4double nova_x = 215. * cm;  
  G4double nova_y = -143. * cm;
  G4double nova_z = 830. * cm;

  //
  // World
  //
  G4double world_sizeXY = 1.2 * env_sizeXY + std::abs(nova_x)*2 + std::abs(nova_y)*2 + 1.0 * m;  // Add some extra space to the world size
  G4double world_sizeZ = 1.2 * env_sizeZ + std::abs(nova_z)*2 + 1.0 * m;  // Add some extra space to the world size
  G4Material* world_mat = nist->FindOrBuildMaterial("G4_AIR");

  auto solidWorld =
    new G4Box("World",  // its name
              0.5 * world_sizeXY, 0.5 * world_sizeXY, 0.5 * world_sizeZ);  // its size

  auto logicWorld = new G4LogicalVolume(solidWorld,  // its solid
                                        world_mat,  // its material
                                        "World");  // its name

  auto physWorld = new G4PVPlacement(nullptr,  // no rotation
                                     G4ThreeVector(), 
                                     logicWorld,  // its logical volume
                                     "World",  // its name
                                     nullptr,  // its mother  volume
                                     false,  // no boolean operation
                                     0,  // copy number
                                     checkOverlaps);  // overlaps checking

  //
  // Envelope
  //
  auto solidEnv = new G4Box("Envelope",  // its name
                            0.5 * env_sizeXY, 0.5 * env_sizeXY, 0.5 * env_sizeZ);  // its size

  auto logicEnv = new G4LogicalVolume(solidEnv,  // its solid
                                      env_mat,  // its material
                                      "Envelope");  // its name

  new G4PVPlacement(nullptr,  // no rotation
                    G4ThreeVector(nova_x, nova_y, nova_z), 
                    logicEnv,  // its logical volume
                    "Envelope",  // its name
                    logicWorld,  // its mother  volume
                    false,  // no boolean operation
                    0,  // copy number
                    checkOverlaps);  // overlaps checking

  //Create a Rotation Matrix for placing the collimator and NOvA detector
  G4RotationMatrix* Rotation = new G4RotationMatrix();
  Rotation->rotateX(0*deg);
  Rotation->rotateY(90*deg);
  Rotation->rotateZ(0*deg);

  G4double collimator_length = 142.24 * cm;  // Length of the collimator

  //
  // Tapered concrete hollow cylinder
  //

  // Define the Benelex material (C_6 H_10 O_5 cellulose)
  // Used this thesis as reference (p. 132): https://lss.fnal.gov/archive/thesis/2000/fermilab-thesis-2006-16.pdf
  G4Element* elH = nist->FindOrBuildElement("H");
  G4Element* elC = nist->FindOrBuildElement("C");
  G4Element* elO = nist->FindOrBuildElement("O");
  G4Material* benelex = new G4Material("Benelex", 1.37*g/cm3, 3);
  benelex->AddElement(elC, 6);
  benelex->AddElement(elH, 10);
  benelex->AddElement(elO, 5);

  G4double small_inner_radius = 12.7/2. * cm;
  G4double small_outer_radius = 15.24/2. * cm;
  G4double large_inner_radius = 21.5/2. * cm;
  G4double large_outer_radius = 32.0/2. * cm;
  G4double cylinder_height = collimator_length;
  auto solidCylinder = new G4Cons("TaperedCylinder", 
                                  small_inner_radius, small_outer_radius, 
                                  large_inner_radius, large_outer_radius, 
                                  cylinder_height / 2, 0 * deg, 360 * deg);
  auto logicCylinder = new G4LogicalVolume(solidCylinder, benelex, "TaperedCylinder");
  G4ThreeVector positionCylinder(cylinder_height / 2 + 1.0 * cm, 0, 0); 
  G4RotationMatrix* RotationCyl = new G4RotationMatrix();
  RotationCyl->rotateX(0*deg);
  RotationCyl->rotateY(-90*deg);
  RotationCyl->rotateZ(0*deg);
  new G4PVPlacement(RotationCyl, positionCylinder, logicCylinder, "TaperedCylinder", logicEnv, false, 0, checkOverlaps);



  ////
  // Poly Shielding as a Rectangle with a rectangular hole
  ////
  G4Material* poly_mat = nist->FindOrBuildMaterial("G4_POLYETHYLENE");
  G4double poly_width = 72.64 * cm;
  G4double poly_height = 48.26 * cm;
  G4double poly_depth = 76.2 * cm;  
  auto solidPoly = new G4Box("Poly", poly_width / 2, poly_height / 2, poly_depth / 2);

  //
  // Tapered Collimator hole
  //
  // Hole: span the full poly depth, following the cone's actual taper
  auto coneR = [&](G4double s) {   // cone outer radius at distance s from its small end
    return s * (large_outer_radius - small_outer_radius) / collimator_length + small_outer_radius;
  };
  G4double ext       = 0.1 * cm;   // hole sticks out past each poly face (avoids coincident surfaces)
  G4double clearance = 0.05 * cm;  // gap between cone and hole wall
  G4double r_front   = coneR(0) + clearance;
  G4double r_back    = coneR(poly_depth) + clearance;
  G4double hole_depth = poly_depth + 2 * ext;

  auto solidTaperedHole = new G4Trd("TaperedHole",
                                    r_front, r_back,   // half-x at -z and +z ends
                                    r_front, r_back,   // half-y at -z and +z ends
                                    hole_depth / 2);

  // Combine the poly and the hole using a subtraction solid
  G4SubtractionSolid* polyWithHole = new G4SubtractionSolid("PolyWithHole", solidPoly, solidTaperedHole);
  auto logicPolyWithHole = new G4LogicalVolume(polyWithHole, poly_mat, "PolyWithHole");
  G4ThreeVector positionPoly(poly_depth/2 + 1.0*cm, 0, 0); 
  new G4PVPlacement(RotationCyl, positionPoly, logicPolyWithHole, "PolyWithHole", logicEnv, false, 0, checkOverlaps);

  // Edit visualization attributes for the poly
  G4VisAttributes* polycollimatorVisAttr = new G4VisAttributes(G4Colour(1.0, 0.0, 1.0));  // Pink color
  polycollimatorVisAttr->SetVisibility(true);
  logicPolyWithHole->SetVisAttributes(polycollimatorVisAttr);
    

  //
  // Create a wall representing NOvA
  //
  G4Material* nova_mat = nist->FindOrBuildMaterial("G4_POLYVINYL_CHLORIDE"); // PVC material for the nova
  G4double nova_thickness = 10. * cm;  // Thickness of the nova
  //G4double nova_z_position = (collimator_length / 2) + nova_distance_from_small_end + nova_thickness / 2;  // Position of the nova along the z-axis
  G4double nova_sizeXY = 500.0 * cm;  // Size of the nova
  auto solidnova = new G4Box("Nova", nova_sizeXY / 2, nova_sizeXY / 2, nova_thickness / 2);  // Thin nova
  auto logicnova = new G4LogicalVolume(solidnova, nova_mat, "Nova");
  G4ThreeVector positionnova(-nova_thickness / 2, 0, 0);
  new G4PVPlacement(Rotation, positionnova, logicnova, "Nova", logicEnv, false, 0, checkOverlaps);

  // Edit visualization attributes for the nova
  G4VisAttributes* novaVisAttr = new G4VisAttributes(G4Colour(0.0, 0.0, 1.0, 0.7));  // Faint blue color with some transparency
  novaVisAttr->SetVisibility(true);
  logicnova->SetVisAttributes(novaVisAttr);
  logicWorld->SetVisAttributes(G4VisAttributes::GetInvisible());
  logicEnv->SetVisAttributes(G4VisAttributes::GetInvisible());


  // Set NOvA detector plane as scoring volume
  //
  fScoringVolume = logicnova;

  //
  // always return the physical World
  //
  return physWorld;
}

//....oooOO0OOooo........oooOO0OOooo........oooOO0OOooo........oooOO0OOooo......

}  // namespace NeutronColl
