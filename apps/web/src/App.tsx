import { AgentEvalSection } from "./components/AgentEvalSection";
import { ArchitectureSection } from "./components/ArchitectureSection";
import { BenchmarksSection } from "./components/BenchmarksSection";
import { CapabilitiesSection } from "./components/CapabilitiesSection";
import { DriftSimulation } from "./components/DriftSimulation";
import { FaqSection } from "./components/FaqSection";
import { FooterSection } from "./components/FooterSection";
import { HeroSection } from "./components/HeroSection";
import { Navbar } from "./components/Navbar";
import { PhilosophySection } from "./components/PhilosophySection";
import { ProblemSection } from "./components/ProblemSection";
import { QuickstartTabs } from "./components/QuickstartTabs";
import { StudioGallery } from "./components/StudioGallery";

export function App() {
  return (
    <div className="min-h-screen bg-[#0B1210] text-[#EDF7F1]">
      <Navbar />
      <main id="main-content" tabIndex={-1}>
        <HeroSection />
        <ProblemSection />
        <DriftSimulation />
        <CapabilitiesSection />
        <StudioGallery />
        <ArchitectureSection />
        <QuickstartTabs />
        <BenchmarksSection />
        <AgentEvalSection />
        <PhilosophySection />
        <FaqSection />
      </main>
      <FooterSection />
    </div>
  );
}
export default App;
