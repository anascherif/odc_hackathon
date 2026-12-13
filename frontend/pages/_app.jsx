import 'boosted/dist/css/boosted-grid.min.css';
import 'boosted/dist/css/boosted-utilities.min.css';
import '@/styles/app.css';
import { FilterProvider } from '@/state/filters';
import AgentDrawer from '@/components/layout/AgentDrawer';

export default function App({ Component, pageProps }) {
  return (
    <FilterProvider>
      <Component {...pageProps} />
      {/* outside the pages so the conversation survives the navigation the assistant triggers */}
      <AgentDrawer />
    </FilterProvider>
  );
}
