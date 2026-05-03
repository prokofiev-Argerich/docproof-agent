import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DocProof - 文档审校助手",
  description: "AI 驱动的文档格式与语言审校工具",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="zh-CN">
      <body className="min-h-screen bg-gray-50 text-gray-900 antialiased">
        <header className="border-b bg-white">
          <div className="mx-auto max-w-3xl px-4 py-4">
            <h1 className="text-lg font-semibold">DocProof</h1>
            <p className="text-sm text-gray-500">文档审校助手</p>
          </div>
        </header>
        <main className="mx-auto max-w-3xl px-4 py-8">{children}</main>
      </body>
    </html>
  );
}
