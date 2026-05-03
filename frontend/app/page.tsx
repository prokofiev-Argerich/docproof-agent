"use client";

import { useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import type { UploadResponse } from "@/types/api";
import FileUpload from "@/components/FileUpload";
import ReviewConfigForm from "@/components/ReviewConfigForm";

type Step = "upload" | "config";

export default function HomePage() {
  const router = useRouter();
  const [step, setStep] = useState<Step>("upload");
  const [upload, setUpload] = useState<UploadResponse | null>(null);

  const handleUploadSuccess = useCallback((resp: UploadResponse) => {
    setUpload(resp);
    setStep("config");
  }, []);

  const handleTaskCreated = useCallback(
    (taskId: string) => {
      router.push(`/tasks/${taskId}`);
    },
    [router]
  );

  return (
    <div className="space-y-6">
      <section className="bg-white rounded-xl shadow-sm border p-6">
        <h2 className="text-base font-medium mb-4">
          {step === "upload" ? "上传文档" : "审校设置"}
        </h2>

        {step === "upload" && (
          <FileUpload onUploadSuccess={handleUploadSuccess} />
        )}

        {step === "config" && upload && (
          <ReviewConfigForm
            documentId={upload.document_id}
            filename={upload.filename}
            onTaskCreated={handleTaskCreated}
          />
        )}
      </section>
    </div>
  );
}
