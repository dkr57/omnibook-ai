import { BookPreviewShell } from "@/components/book/BookPreviewShell";
import type { RenderMode } from "@/lib/types";

type BookPageProps = {
  params: { job_id: string };
  searchParams?: { mode?: string };
};

export default function BookPreviewPage({
  params,
  searchParams,
}: BookPageProps) {
  const raw = searchParams?.mode;
  const modeOverride: RenderMode | undefined =
    raw === "PICTURE_BOOK"
      ? "PICTURE_BOOK"
      : raw === "GRADED_READER"
        ? "GRADED_READER"
        : undefined;

  return <BookPreviewShell jobId={params.job_id} mode={modeOverride} />;
}
