import 'boosted/dist/css/boosted.min.css';
import '@/styles/app.css';
import { FilterProvider } from '@/state/filters';

export default function App({ Component, pageProps }) {
  return (
    <FilterProvider>
      <Component {...pageProps} />
    </FilterProvider>
  );
}
