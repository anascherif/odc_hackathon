import { Head, Html, Main, NextScript } from 'next/document'

export default function Document() {
  return (
    <Html lang="en" data-bs-theme="light">
      <Head>
        <meta name="description" content="NetVision CX Pulse: from cells to customers" />
      </Head>
      <body>
        <Main />
        <NextScript />
      </body>
    </Html>
  )
}
