export const metadata = { title: "Title Cards" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body style={{ margin: 0, font: "15px/1.5 system-ui, sans-serif", background: "#0f1115", color: "#e8e9ec" }}>
        {children}
      </body>
    </html>
  );
}
