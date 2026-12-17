import { SearchX } from "lucide-react";
import Link from "next/link";
import { EmptyState } from "@/components/states";
import { buttonVariants } from "@/components/ui/button";

export default function NotFound() {
  return (
    <EmptyState
      icon={SearchX}
      title="Page not found"
      description="The page or record you are looking for does not exist or was deleted."
      action={
        <Link href="/" className={buttonVariants({ variant: "outline" })}>
          Back to dashboard
        </Link>
      }
    />
  );
}
