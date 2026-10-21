//
// ********************************************************************
// * Author: Taylor Contreras                                         *
// * Date: 2026-09-12                                                 *
// * Description: Primary generator action for the NeutronCollimator  *
// * simulation.                                                      *
// ********************************************************************
//
/// \file PrimaryGeneratorAction.cc
/// \brief Implementation of the NeutronColl::PrimaryGeneratorAction class

#include "PrimaryGeneratorAction.hh"

#include "RunAction.hh"

#include "G4Box.hh"
#include "G4LogicalVolume.hh"
#include "G4LogicalVolumeStore.hh"
#include "G4GeneralParticleSource.hh"
#include "G4ParticleTable.hh"
#include "G4PrimaryParticle.hh"
#include "G4PrimaryVertex.hh"
#include "G4SystemOfUnits.hh"
#include "Randomize.hh"

#include <fstream>

namespace NeutronColl
{

//....oooOO0OOooo........oooOO0OOooo........oooOO0OOooo........oooOO0OOooo......

PrimaryGeneratorAction::PrimaryGeneratorAction(RunAction* runAction)
  : fRunAction(runAction)
{
  //G4int n_particle = 1;
  fGeneralParticleSource = new G4GeneralParticleSource();

  // default particle kinematic
  G4ParticleTable* particleTable = G4ParticleTable::GetParticleTable();
  G4String particleName;
  G4ParticleDefinition* particle = particleTable->FindParticle(particleName = "neutron");
  fGeneralParticleSource->SetParticleDefinition(particle);
}

//....oooOO0OOooo........oooOO0OOooo........oooOO0OOooo........oooOO0OOooo......

PrimaryGeneratorAction::~PrimaryGeneratorAction()
{
  delete fGeneralParticleSource;
}

//....oooOO0OOooo........oooOO0OOooo........oooOO0OOooo........oooOO0OOooo......

void PrimaryGeneratorAction::GeneratePrimaries(G4Event* event)
{
  // this function is called at the begining of ecah event
  //

  // In order to avoid dependence of PrimaryGeneratorAction
  // on DetectorConstruction class we get Envelope volume
  // from G4LogicalVolumeStore.

  G4double envSizeXY = 0;
  G4double envSizeZ = 0;

  if (!fEnvelopeBox) {
    G4LogicalVolume* envLV = G4LogicalVolumeStore::GetInstance()->GetVolume("Envelope");
    if (envLV) fEnvelopeBox = dynamic_cast<G4Box*>(envLV->GetSolid());
  }

  if (fEnvelopeBox) {
    envSizeXY = fEnvelopeBox->GetXHalfLength() * 2.;
    envSizeZ = fEnvelopeBox->GetZHalfLength() * 2.;
  }
  else {
    G4ExceptionDescription msg;
    msg << "Envelope volume of box shape not found.\n";
    msg << "Perhaps you have changed geometry.\n";
    msg << "The gun will be place at the center.";
    G4Exception("PrimaryGeneratorAction::GeneratePrimaries()", "MyCode0002", JustWarning, msg);
  }

  //
  // Position of DTG relative to NOvA detector
  //
  G4double nova_x = 215. * cm;  
  G4double nova_y = -143. * cm;
  G4double nova_z = 830. * cm;

  G4double dtg_radius = 60 * cm;
  G4double dtg_length = 76.2 * cm;

  G4double x0 = nova_x - dtg_length * (G4UniformRand() - 0.5); // 215 + 76.2/2 = 254.1
  G4double y0 = nova_y - dtg_radius * (G4UniformRand() - 0.5); // -143 
  G4double z0 = nova_z - dtg_radius * (G4UniformRand() - 0.5); // 830

  fGeneralParticleSource->SetParticlePosition(G4ThreeVector(x0, y0, z0));

  fGeneralParticleSource->GeneratePrimaryVertex(event);

  const std::string csvFileName = fRunAction ? fRunAction->GetPrimaryCsvFileName()
                                           : "/Users/tcontrer/Development/NeutronGenerator/NeutronCollimator/primary_particles.csv";
  std::ofstream csvFile(csvFileName, std::ios::app);
  if (csvFile.is_open()) {
    for (G4int i = 0; i < event->GetNumberOfPrimaryVertex(); ++i) {
      const G4PrimaryVertex* vertex = event->GetPrimaryVertex(i);
      if (!vertex) continue;

      const G4ThreeVector vertexPosition = vertex->GetPosition();
      for (G4int j = 0; j < vertex->GetNumberOfParticle(); ++j) {
        const G4PrimaryParticle* primary = vertex->GetPrimary(j);
        if (!primary) continue;

        const G4ParticleDefinition* particleDefinition = primary->GetParticleDefinition();
        const G4ThreeVector momentum = primary->GetMomentum();

        csvFile << event->GetEventID() << ","
                << (particleDefinition ? particleDefinition->GetParticleName() : "unknown") << ","
                << vertexPosition.x() / cm << "," << vertexPosition.y() / cm << "," << vertexPosition.z() / cm << ","
                << momentum.x() / (MeV / CLHEP::c_light) << "," << momentum.y() / (MeV / CLHEP::c_light) << "," << momentum.z() / (MeV / CLHEP::c_light) << ","
                << primary->GetKineticEnergy() / MeV << "\n";
      }
    }
    csvFile.close();
  }
}

//....oooOO0OOooo........oooOO0OOooo........oooOO0OOooo........oooOO0OOooo......

}  // namespace NeutronColl
