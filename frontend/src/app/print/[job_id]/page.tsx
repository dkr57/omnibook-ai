import { PrintLayout } from "@/components/print/PrintLayout";

type PrintPageProps = {
  params: { job_id: string };
};

export default function PrintPage({ params }: PrintPageProps) {
  return (
    <div className="print-route min-h-screen bg-white">
      <PrintLayout jobId={params.job_id} />
    </div>
  );
}
