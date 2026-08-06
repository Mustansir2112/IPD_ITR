import { UploadCloud } from "lucide-react";
import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import toast from "react-hot-toast";

export const MAX_FILES = 10;

export function DropZone({
  onFilesAdded,
  currentCount,
  disabled = false,
}: {
  onFilesAdded: (files: File[]) => void;
  currentCount: number;
  disabled?: boolean;
}) {
  const onDrop = useCallback(
    (accepted: File[], rejected: readonly unknown[]) => {
      if (rejected.length > 0) {
        toast.error("Only PDF files can be uploaded.");
      }
      const room = MAX_FILES - currentCount;
      if (room <= 0) {
        toast.error(`You can upload at most ${MAX_FILES} documents.`);
        return;
      }
      if (accepted.length > room) {
        toast.error(`Only ${room} more document(s) can be added.`);
      }
      if (accepted.length > 0) onFilesAdded(accepted.slice(0, room));
    },
    [currentCount, onFilesAdded],
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "application/pdf": [".pdf"] },
    disabled,
  });

  return (
    <div
      {...getRootProps()}
      className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-10 text-center transition-colors ${
        isDragActive
          ? "border-ink-500 bg-ink-100"
          : "border-ink-200 bg-ink-50 hover:border-ink-300"
      } ${disabled ? "cursor-not-allowed opacity-60" : ""}`}
    >
      <input {...getInputProps()} />
      <UploadCloud className="h-7 w-7 text-ink-500" aria-hidden="true" />
      <p className="mt-3 text-sm font-medium text-ink-900">
        {isDragActive ? "Drop your documents here" : "Drag documents here, or click to browse"}
      </p>
      <p className="mt-1 text-xs text-ink-500">
        PDF only, up to {MAX_FILES} files. Form 16, Form 26AS, bank statements,
        or a profit and loss statement.
      </p>
    </div>
  );
}
