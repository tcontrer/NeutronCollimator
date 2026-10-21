//
// ********************************************************************
// * Author: Taylor Contreras                                         *
// * Date: 2026-09-12                                                 *
// * Description: Run action for the NeutronCollimator simulation.    *
// ********************************************************************
//
/// \file RunAction.hh
/// \brief Definition of the NeutronColl::RunAction class

#ifndef NeutronCollRunAction_h
#define NeutronCollRunAction_h 1

#include "G4UserRunAction.hh"

#include "G4Accumulable.hh"
#include "globals.hh"

class G4Run;

namespace NeutronColl
{

/// Run action class
///
/// In EndOfRunAction(), it calculates the dose in the selected volume
/// from the energy deposit accumulated via stepping and event actions.
/// The computed dose is then printed on the screen.

class RunAction : public G4UserRunAction
{
  public:
    RunAction();
    ~RunAction() override = default;

    void BeginOfRunAction(const G4Run*) override;
    void EndOfRunAction(const G4Run*) override;

    void AddEdep(G4double edep);
    const std::string& GetOutputFileName() const { return fOutputFileName; }
    const std::string& GetPrimaryCsvFileName() const { return fPrimaryCsvFileName; }

  private:
    G4Accumulable<G4double> fEdep = 0.;
    G4Accumulable<G4double> fEdep2 = 0.;
    std::string fOutputFileName = "/Users/tcontrer/Development/NeutronGenerator/NeutronCollimator/textgen_output.txt";
    std::string fPrimaryCsvFileName = "/Users/tcontrer/Development/NeutronGenerator/NeutronCollimator/primary_particles.csv";
};

}  // namespace NeutronColl

#endif
