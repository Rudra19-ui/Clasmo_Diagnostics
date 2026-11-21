import { Link } from 'react-router-dom';
import Footer from '../components/Footer';
import Layout from '../components/Layout';

export default function Administration() {
  return (
    <Layout activePage="administration">
      <main className="dash-main admin-content-main">
        <nav className="breadcrumb" aria-label="Breadcrumb">
          <ul>
            <li><Link to="/search">Home</Link></li>
            <li>Administration</li>
          </ul>
        </nav>
        <h2 className="page-heading">Administration</h2>
      </main>
      <Footer />
    </Layout>
  );
}
