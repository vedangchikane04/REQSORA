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
import type { Project, ProjectPriority, ProjectStatus } from "@/types/api";

const projectSchema = z
  .object({
    name: z.string().min(2, "Project name must be at least 2 characters.").max(200),
    description: z.string().max(5000).optional().or(z.literal("")),
    status: z.enum(["PLANNING", "ACTIVE", "ON_HOLD", "COMPLETED", "CANCELLED"]),
    priority: z.enum(["LOW", "MEDIUM", "HIGH", "CRITICAL"]),
    start_date: z.string().optional().or(z.literal("")),
    target_date: z.string().optional().or(z.literal("")),
  })
  .refine(
    (data) => {
      if (data.start_date && data.target_date) {
        return data.target_date >= data.start_date;
      }
      return true;
    },
    {
      message: "Target date cannot be earlier than start date.",
      path: ["target_date"],
    }
  );

type FormValues = z.infer<typeof projectSchema>;

interface ProjectFormModalProps {
  open: boolean;
  onClose: () => void;
  initialProject?: Project | null;
  onSubmit: (values: {
    name: string;
    description: string | null;
    status: ProjectStatus;
    priority: ProjectPriority;
    start_date: string | null;
    target_date: string | null;
  }) => Promise<void>;
  isSubmitting: boolean;
}

export function ProjectFormModal({
  open,
  onClose,
  initialProject,
  onSubmit,
  isSubmitting,
}: ProjectFormModalProps) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(projectSchema),
    defaultValues: {
      name: "",
      description: "",
      status: "PLANNING",
      priority: "MEDIUM",
      start_date: "",
      target_date: "",
    },
  });

  useEffect(() => {
    if (open) {
      reset({
        name: initialProject?.name ?? "",
        description: initialProject?.description ?? "",
        status: initialProject?.status ?? "PLANNING",
        priority: initialProject?.priority ?? "MEDIUM",
        start_date: initialProject?.start_date ?? "",
        target_date: initialProject?.target_date ?? "",
      });
    }
  }, [open, initialProject, reset]);

  const submitHandler = async (values: FormValues) => {
    await onSubmit({
      name: values.name.trim(),
      description: values.description?.trim() ? values.description.trim() : null,
      status: values.status,
      priority: values.priority,
      start_date: values.start_date || null,
      target_date: values.target_date || null,
    });
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={initialProject ? "Edit Project" : "Create Project"}
      description={
        initialProject
          ? "Update project scope metadata, status, or target delivery dates."
          : "Register a new delivery initiative within the active organization."
      }
    >
      <form onSubmit={handleSubmit(submitHandler)} className="space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="proj_name">Project Name</Label>
          <Input
            id="proj_name"
            placeholder="Enterprise Billing Portal v2"
            {...register("name")}
          />
          {errors.name && <p className="text-xs text-red-600">{errors.name.message}</p>}
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="proj_desc">Description</Label>
          <Textarea
            id="proj_desc"
            placeholder="Summary of deliverables, client context, and milestones..."
            {...register("description")}
          />
          {errors.description && (
            <p className="text-xs text-red-600">{errors.description.message}</p>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="proj_status">Status</Label>
            <Select id="proj_status" {...register("status")}>
              <option value="PLANNING">Planning</option>
              <option value="ACTIVE">Active</option>
              <option value="ON_HOLD">On Hold</option>
              <option value="COMPLETED">Completed</option>
              <option value="CANCELLED">Cancelled</option>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="proj_priority">Priority</Label>
            <Select id="proj_priority" {...register("priority")}>
              <option value="LOW">Low</option>
              <option value="MEDIUM">Medium</option>
              <option value="HIGH">High</option>
              <option value="CRITICAL">Critical</option>
            </Select>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="proj_start">Start Date</Label>
            <Input id="proj_start" type="date" {...register("start_date")} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="proj_target">Target Date</Label>
            <Input id="proj_target" type="date" {...register("target_date")} />
            {errors.target_date && (
              <p className="text-xs text-red-600">{errors.target_date.message}</p>
            )}
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting
              ? "Saving..."
              : initialProject
                ? "Save Changes"
                : "Create Project"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
