
import { Link } from "react-router-dom";
import Header from "../components/Header";
import { getUserId } from "../lib/userStore";

const services = [
  {
    number: "01",
    title: "Scholarship Discovery",
    description:
      "Discover government, private and university scholarships that match your academic background.",
  },
  {
    number: "02",
    title: "Personalized Recommendations",
    description:
      "Get opportunities ranked using your profile and available eligibility criteria.",
  },
  {
    number: "03",
    title: "Application Guidance",
    description:
      "Understand eligibility, benefits, required documents and application procedures.",
  },
  {
    number: "04",
    title: "Application Tracking",
    description:
      "Keep your saved opportunities and application progress organized in one place.",
  },
  {
    number: "05",
    title: "AI Student Assistant",
    description:
      "Ask questions about scholarships, education loans and government schemes.",
  },
  {
    number: "06",
    title: "Deadline Notifications",
    description:
      "Stay informed about available deadline reminders and opportunity updates.",
  },
];

export default function WelcomePage() {
  const returningUser = Boolean(getUserId());

  return (
    <div className="min-h-screen bg-white">
      <Header />

      <main>
        <section className="overflow-hidden bg-slate-50">
          <div className="mx-auto grid max-w-7xl items-center gap-12 px-6 py-20 lg:grid-cols-2 lg:py-28">
            <div>
              <p className="text-sm font-semibold uppercase tracking-widest text-indigo-600">
                Your education funding companion
              </p>

              <h1 className="mt-5 text-4xl font-bold leading-tight tracking-tight text-slate-950 sm:text-6xl">
                Your education.
                <span className="block text-indigo-600">
                  Your opportunities.
                </span>
                Your future.
              </h1>

              <p className="mt-6 max-w-xl text-lg leading-8 text-slate-600">
                Discover scholarships, education loans and government schemes
                with personalized recommendations and application guidance.
              </p>

              <div className="mt-9 flex flex-wrap gap-4">
                <Link
                  to={returningUser ? "/dashboard" : "/profile"}
                  className="rounded-lg bg-indigo-600 px-7 py-3.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
                >
                  {returningUser ? "Go to Dashboard" : "Create Your Profile"}
                </Link>

                <a
                  href="#services"
                  className="rounded-lg border border-slate-300 bg-white px-7 py-3.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-100"
                >
                  Explore Services
                </a>
              </div>

              <p className="mt-5 text-xs text-slate-500">
                Personalized discovery. Clear eligibility information.
                Better application preparation.
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm sm:p-10">
              <p className="text-sm font-semibold text-indigo-600">
                EDU GUIDE AI
              </p>
              <h2 className="mt-3 text-2xl font-bold text-slate-900">
                Everything you need to find educational funding.
              </h2>

              <div className="mt-8 space-y-5">
                {[
                  ["Discover", "Find relevant funding opportunities."],
                  ["Understand", "Check scheme details and requirements."],
                  ["Prepare", "Know which documents you need."],
                  ["Track", "Organize your application progress."],
                ].map(([title, description], index) => (
                  <div key={title} className="flex gap-4">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-sm font-bold text-indigo-700">
                      {index + 1}
                    </div>
                    <div>
                      <h3 className="font-semibold text-slate-900">{title}</h3>
                      <p className="mt-1 text-sm text-slate-500">
                        {description}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section id="services" className="mx-auto max-w-7xl px-6 py-20">
          <div className="max-w-2xl">
            <p className="text-sm font-semibold uppercase tracking-widest text-indigo-600">
              Our services
            </p>
            <h2 className="mt-3 text-3xl font-bold text-slate-900">
              Support throughout your education funding journey
            </h2>
            <p className="mt-4 text-slate-600">
              From finding opportunities to understanding the application
              process, access the information you need in one platform.
            </p>
          </div>

          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {services.map((service) => (
              <div
                key={service.number}
                className="rounded-xl border border-slate-200 bg-white p-6 transition hover:-translate-y-1 hover:shadow-md"
              >
                <p className="text-sm font-semibold text-indigo-600">
                  {service.number}
                </p>
                <h3 className="mt-4 text-lg font-semibold text-slate-900">
                  {service.title}
                </h3>
                <p className="mt-3 text-sm leading-6 text-slate-600">
                  {service.description}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section className="bg-slate-950 px-6 py-16 text-center">
          <h2 className="text-3xl font-bold text-white">
            Start discovering your opportunities
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-slate-300">
            Create your student profile and explore funding opportunities
            relevant to your education.
          </p>
          <Link
            to={returningUser ? "/dashboard" : "/profile"}
            className="mt-8 inline-block rounded-lg bg-white px-7 py-3.5 text-sm font-semibold text-slate-900 hover:bg-slate-100"
          >
            {returningUser ? "Open Dashboard" : "Get Started"}
          </Link>
        </section>
      </main>

      <footer className="border-t border-slate-200 px-6 py-6 text-center text-xs text-slate-500">
        SchemeSync · Your education funding companion
      </footer>
    </div>
  );
}
