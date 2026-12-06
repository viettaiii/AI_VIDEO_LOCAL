import { useParams } from "react-router-dom";
import { EmptyState, PageHeader } from "@/components/ui";

export function PlannedPage() {
  const { module } = useParams();
  const name = module ? module.replace(/-/g, " ") : "This page";
  return (
    <>
      <PageHeader title={name.charAt(0).toUpperCase() + name.slice(1)} />
      <EmptyState title="Planned — not implemented yet" hint="This module is on the roadmap (see docs/product/ROADMAP.md). Nothing here works yet." />
    </>
  );
}
