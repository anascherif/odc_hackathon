// Customers (tasks F4, F5): target lists, search by reference, scorecard in the side panel.
import { useRouter } from 'next/router'
import AppLayout from '../src/components/layout/AppLayout'
import TargetList from '../src/components/lists/TargetList'
import CustomerCard from '../src/components/panels/CustomerCard'

export default function CustomersPage() {
  const router = useRouter()
  const { ref, site, deleg, gov } = router.query
  const extra = Object.fromEntries(Object.entries({ site, deleg }).filter(([, v]) => v))
  const open = (r) => router.push({ pathname: '/customers', query: { ...router.query, ref: r } }, undefined, { shallow: true })
  return (
    <AppLayout title="Customers" breadcrumb={false} side={ref ? <CustomerCard customerRef={String(ref)} /> : <p className="nv-caption">Select a customer, or type a reference (C-######) in the search box.</p>}>
      <h1 className="nv-page-title">Customers</h1>
      {gov ? <p className="nv-caption">Use the governorate filter above to scope the list.</p> : null}
      <TargetList extra={extra} onOpen={open} />
    </AppLayout>
  )
}
