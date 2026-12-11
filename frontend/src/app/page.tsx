import { ApiWakeBanner } from "@/components/ApiWakeBanner";
import { OnboardingWizard } from "@/components/onboarding/OnboardingWizard";

export default function HomePage() {
  return (
    <>
      <div className="px-4 pt-4 sm:px-6">
        <ApiWakeBanner />
      </div>
      <OnboardingWizard />
    </>
  );
}
