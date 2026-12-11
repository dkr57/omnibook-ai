import { OnboardingWizard } from "@/components/onboarding/OnboardingWizard";

export default function HomePage() {
  // Wake banner lives inside the wizard Shell (shared useBackendWake hook).
  return <OnboardingWizard />;
}
