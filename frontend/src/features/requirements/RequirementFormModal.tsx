import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import type { ProjectPriority, ProjectRequirement, RequirementStatus } from "@/types/api";

const requirementSchema = z.object({
  requirement_code: z.string().min(1, "Requirement code is required.").max(64),
  title: z.string().min(2, "Title must be at least 2 characters.").max(255),
  description: z.string().max(5000).optional().or(z.literal("")),
  category: z.string().max(100).optional().or(z.literal("")),
  priority: z.enum(["LOW", "MEDIUM", "HIGH", "CRITICAL"]),
  current_status: z.enum([
    "NOT_STARTED",
    "IN_PROGRESS",
    "EVIDENCE_FOUND",
    "NEEDS_VERIFICATION",
    "VERIFIED",
    "BLOCKED",
    "INCOMPLETE",
    "UNCERTAIN",
  ]),
  acceptance_criteria: z.string().max(8000).optional().or(z.literal("")),
});

type FormValues = z.infer<typeof requirementSchema>;

interface RequirementFormModalProps {
  open: boolean;
  onClose: () => void;
  initialRequirement?: ProjectRequirement | null;
  onSubmit: (values: {
    requirement_code: string;
    title: string;
    description: string | null;
    category: string | null;
    priority: ProjectPriority;
    current_status: RequirementStatus;
    acceptance_criteria: string | null;
  }) => Promise<void>;
  isSubmitting: boolean;
}

export function RequirementFormModal({
  open,
  onClose,
  initialRequirement,
  onSubmit,
  isSubmitting,
}: RequirementFormModalProps) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(requirementSchema),
    defaultValues: {
      requirement_code: "",
      title: "",
      description: "",
      category: "",
      priority: "MEDIUM",
      current_status: "NOT_STARTED",
      acceptance_criteria: "",
    },
  });

  useEffect(() => {
    if (open) {
      reset({
        requirement_code: initialRequirement?.requirement_code ?? "",
        title: initialRequirement?.title ?? "",
        description: initialRequirement?.description ?? "",
        category: initialRequirement?.category ?? "",
        priority: initialRequirement?.priority ?? "MEDIUM",
        current_status: initialRequirement?.current_status ?? "NOT_STARTED",
        acceptance_criteria: initialRequirement?.acceptance_criteria ?? "",
      });
    }
  }, [open, initialRequirement, reset]);

  const submitHandler = async (values: FormValues) => {
    await onSubmit({
      requirement_code: values.requirement_code.trim(),
      title: values.title.trim(),
      description: values.description?.trim() ? values.description.trim() : null,
      category: values.category?.trim() ? values.category.trim() : null,
      priority: values.priority,
      current_status: values.current_status,
      acceptance_criteria: values.acceptance_criteria?.trim()
        ? values.acceptance_criteria.trim()
        : null,
    });
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={initialRequirement ? "Edit Requirement" : "Add Requirement"}
      description="Capture structured requirement definitions and verifiable acceptance criteria."
      maxWidthClass="max-w-xl"
    >
      <form onSubmit={handleSubmit(submitHandler)} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-1.5">
            <Label htmlFor="req_code">Code</Label>
            <Input id="req_code" placeholder="REQ-101" {...register("requirement_code")} />
            {errors.requirement_code && (
              <p className="text-xs text-red-600">{errors.requirement_code.message}</p>
            )}
          </div>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="req_category">Category</Label>
            <Input id="req_category" placeholder="Security, Billing, API..." {...register("category")} />
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="req_title">Title</Label>
          <Input
            id="req_title"
            placeholder="Support SAML 2.0 single sign-on configuration"
            {...register("title")}
          />
          {errors.title && <p className="text-xs text-red-600">{errors.title.message}</p>}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="req_priority">Priority</Label>
            <Select id="req_priority" {...register("priority")}>
              <option value="LOW">Low</option>
              <option value="MEDIUM">Medium</option>
              <option value="HIGH">High</option>
              <option value="CRITICAL">Critical</option>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="req_status">Verification Status</Label>
            <Select id="req_status" {...register("current_status")}>
              <option value="NOT_STARTED">Not Started</option>
              <option value="IN_PROGRESS">In Progress</option>
              <option value="EVIDENCE_FOUND">Evidence Found</option>
              <option value="NEEDS_VERIFICATION">Needs Verification</option>
              <option value="VERIFIED">Verified</option>
              <option value="BLOCKED">Blocked</option>
              <option value="INCOMPLETE">Incomplete</option>
              <option value="UNCERTAIN">Uncertain</option>
            </Select>
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="req_desc">Description</Label>
          <Textarea
            id="req_desc"
            placeholder="Detailed specification and business rationale..."
            {...register("description")}
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="req_ac">Acceptance Criteria</Label>
          <Textarea
            id="req_ac"
            placeholder="Given / When / Then conditions required to mark this requirement Verified..."
            {...register("acceptance_criteria")}
          />
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting
              ? "Saving..."
              : initialRequirement
                ? "Save Requirement"
                : "Add Requirement"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
