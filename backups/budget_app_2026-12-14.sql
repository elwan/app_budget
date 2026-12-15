--
-- PostgreSQL database dump
--

\restrict kpFKqZUB7XBbRjZ98FJa4ByRoJ8N0Dnbh1dgWp5zfuJrX8R2kIgtMbeMQ4nVghS

-- Dumped from database version 16.16 (Debian 16.16-1.pgdg13+1)
-- Dumped by pg_dump version 16.11

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: audit_log; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.audit_log (
    id integer NOT NULL,
    table_name text NOT NULL,
    record_id integer NOT NULL,
    action text NOT NULL,
    changed_by integer,
    changed_at timestamp with time zone DEFAULT now()
);
ALTER TABLE ONLY public.audit_log ALTER COLUMN id SET (pg_attver=70218968);
ALTER TABLE ONLY public.audit_log ALTER COLUMN table_name SET (pg_attver=70218968);
ALTER TABLE ONLY public.audit_log ALTER COLUMN record_id SET (pg_attver=70218968);
ALTER TABLE ONLY public.audit_log ALTER COLUMN action SET (pg_attver=70218968);
ALTER TABLE ONLY public.audit_log ALTER COLUMN changed_by SET (pg_attver=70218968);
ALTER TABLE ONLY public.audit_log ALTER COLUMN changed_at SET (pg_attver=70218968);


ALTER TABLE public.audit_log OWNER TO postgres;

--
-- Name: audit_log_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.audit_log_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.audit_log_id_seq OWNER TO postgres;

--
-- Name: audit_log_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.audit_log_id_seq OWNED BY public.audit_log.id;


--
-- Name: currencies; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.currencies (
    code text NOT NULL,
    name text NOT NULL
);
ALTER TABLE ONLY public.currencies ALTER COLUMN code SET (pg_attver=69964104);
ALTER TABLE ONLY public.currencies ALTER COLUMN name SET (pg_attver=69964104);


ALTER TABLE public.currencies OWNER TO postgres;

--
-- Name: documents; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.documents (
    id integer NOT NULL,
    transaction_id integer,
    file_url text NOT NULL,
    mime_type text
);
ALTER TABLE ONLY public.documents ALTER COLUMN id SET (pg_attver=70194480);
ALTER TABLE ONLY public.documents ALTER COLUMN transaction_id SET (pg_attver=70194480);
ALTER TABLE ONLY public.documents ALTER COLUMN file_url SET (pg_attver=70194480);
ALTER TABLE ONLY public.documents ALTER COLUMN mime_type SET (pg_attver=70194480);


ALTER TABLE public.documents OWNER TO postgres;

--
-- Name: documents_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.documents_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.documents_id_seq OWNER TO postgres;

--
-- Name: documents_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.documents_id_seq OWNED BY public.documents.id;


--
-- Name: exchange_rates; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.exchange_rates (
    id integer NOT NULL,
    currency_from text NOT NULL,
    currency_to text NOT NULL,
    rate numeric(18,6) NOT NULL,
    date date NOT NULL,
    CONSTRAINT exchange_rates_rate_check CHECK ((rate > (0)::numeric))
);
ALTER TABLE ONLY public.exchange_rates ALTER COLUMN id SET (pg_attver=69981752);
ALTER TABLE ONLY public.exchange_rates ALTER COLUMN currency_from SET (pg_attver=69981752);
ALTER TABLE ONLY public.exchange_rates ALTER COLUMN currency_to SET (pg_attver=69981752);
ALTER TABLE ONLY public.exchange_rates ALTER COLUMN rate SET (pg_attver=69981752);
ALTER TABLE ONLY public.exchange_rates ALTER COLUMN date SET (pg_attver=69981752);


ALTER TABLE public.exchange_rates OWNER TO postgres;

--
-- Name: exchange_rates_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.exchange_rates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.exchange_rates_id_seq OWNER TO postgres;

--
-- Name: exchange_rates_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.exchange_rates_id_seq OWNED BY public.exchange_rates.id;


--
-- Name: payees; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.payees (
    id integer NOT NULL,
    name text NOT NULL,
    iban text,
    swift text,
    mobile_money text
);
ALTER TABLE ONLY public.payees ALTER COLUMN id SET (pg_attver=70047208);
ALTER TABLE ONLY public.payees ALTER COLUMN name SET (pg_attver=70047208);
ALTER TABLE ONLY public.payees ALTER COLUMN iban SET (pg_attver=70047208);
ALTER TABLE ONLY public.payees ALTER COLUMN swift SET (pg_attver=70047208);
ALTER TABLE ONLY public.payees ALTER COLUMN mobile_money SET (pg_attver=70047208);


ALTER TABLE public.payees OWNER TO postgres;

--
-- Name: payees_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.payees_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.payees_id_seq OWNER TO postgres;

--
-- Name: payees_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.payees_id_seq OWNED BY public.payees.id;


--
-- Name: payment_methods; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.payment_methods (
    id integer NOT NULL,
    name text NOT NULL
);
ALTER TABLE ONLY public.payment_methods ALTER COLUMN id SET (pg_attver=70024952);
ALTER TABLE ONLY public.payment_methods ALTER COLUMN name SET (pg_attver=70024952);


ALTER TABLE public.payment_methods OWNER TO postgres;

--
-- Name: payment_methods_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.payment_methods_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.payment_methods_id_seq OWNER TO postgres;

--
-- Name: payment_methods_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.payment_methods_id_seq OWNED BY public.payment_methods.id;


--
-- Name: payment_schedules; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.payment_schedules (
    id integer NOT NULL,
    project_id integer,
    due_date date NOT NULL,
    amount_xof numeric(18,2) NOT NULL,
    paid_at date,
    payment_method_id integer
);
ALTER TABLE ONLY public.payment_schedules ALTER COLUMN id SET (pg_attver=70170888);
ALTER TABLE ONLY public.payment_schedules ALTER COLUMN project_id SET (pg_attver=70170888);
ALTER TABLE ONLY public.payment_schedules ALTER COLUMN due_date SET (pg_attver=70170888);
ALTER TABLE ONLY public.payment_schedules ALTER COLUMN amount_xof SET (pg_attver=70170888);
ALTER TABLE ONLY public.payment_schedules ALTER COLUMN paid_at SET (pg_attver=70170888);
ALTER TABLE ONLY public.payment_schedules ALTER COLUMN payment_method_id SET (pg_attver=70170888);


ALTER TABLE public.payment_schedules OWNER TO postgres;

--
-- Name: payment_schedules_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.payment_schedules_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.payment_schedules_id_seq OWNER TO postgres;

--
-- Name: payment_schedules_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.payment_schedules_id_seq OWNED BY public.payment_schedules.id;


--
-- Name: project_members; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.project_members (
    id integer NOT NULL,
    project_id integer,
    user_id integer NOT NULL,
    role text NOT NULL,
    CONSTRAINT project_members_role_check CHECK ((role = ANY (ARRAY['owner'::text, 'editor'::text, 'viewer'::text])))
);
ALTER TABLE ONLY public.project_members ALTER COLUMN id SET (pg_attver=70097352);
ALTER TABLE ONLY public.project_members ALTER COLUMN project_id SET (pg_attver=70097352);
ALTER TABLE ONLY public.project_members ALTER COLUMN user_id SET (pg_attver=70097352);
ALTER TABLE ONLY public.project_members ALTER COLUMN role SET (pg_attver=70097352);


ALTER TABLE public.project_members OWNER TO postgres;

--
-- Name: project_members_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.project_members_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.project_members_id_seq OWNER TO postgres;

--
-- Name: project_members_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.project_members_id_seq OWNED BY public.project_members.id;


--
-- Name: projects; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.projects (
    id integer NOT NULL,
    name text NOT NULL,
    category text,
    budget_initial_xof numeric(18,2) DEFAULT 0,
    advance_xof numeric(18,2) DEFAULT 0,
    remaining_xof numeric(18,2) GENERATED ALWAYS AS ((budget_initial_xof - advance_xof)) STORED,
    status text,
    priority integer,
    is_active boolean DEFAULT true,
    details text
);
ALTER TABLE ONLY public.projects ALTER COLUMN id SET (pg_attver=70067704);
ALTER TABLE ONLY public.projects ALTER COLUMN name SET (pg_attver=70067704);
ALTER TABLE ONLY public.projects ALTER COLUMN category SET (pg_attver=70067704);
ALTER TABLE ONLY public.projects ALTER COLUMN budget_initial_xof SET (pg_attver=70067704);
ALTER TABLE ONLY public.projects ALTER COLUMN advance_xof SET (pg_attver=70067704);
ALTER TABLE ONLY public.projects ALTER COLUMN remaining_xof SET (pg_attver=70067704);
ALTER TABLE ONLY public.projects ALTER COLUMN status SET (pg_attver=70067704);
ALTER TABLE ONLY public.projects ALTER COLUMN priority SET (pg_attver=70067704);
ALTER TABLE ONLY public.projects ALTER COLUMN is_active SET (pg_attver=70067704);
ALTER TABLE ONLY public.projects ALTER COLUMN details SET (pg_attver=70067704);


ALTER TABLE public.projects OWNER TO postgres;

--
-- Name: projects_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.projects_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.projects_id_seq OWNER TO postgres;

--
-- Name: projects_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.projects_id_seq OWNED BY public.projects.id;


--
-- Name: transactions; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.transactions (
    id integer NOT NULL,
    project_id integer,
    description text,
    amount_original numeric(18,2) NOT NULL,
    currency_original text NOT NULL,
    amount_xof numeric(18,2) NOT NULL,
    exchange_rate_used numeric(18,6),
    payment_method_id integer,
    payee_id integer,
    transaction_date date,
    is_active boolean DEFAULT true,
    note text,
    CONSTRAINT transactions_amount_xof_check CHECK ((amount_xof >= (0)::numeric))
);
ALTER TABLE ONLY public.transactions ALTER COLUMN id SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN project_id SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN description SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN amount_original SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN currency_original SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN amount_xof SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN exchange_rate_used SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN payment_method_id SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN payee_id SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN transaction_date SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN is_active SET (pg_attver=70128416);
ALTER TABLE ONLY public.transactions ALTER COLUMN note SET (pg_attver=70128416);


ALTER TABLE public.transactions OWNER TO postgres;

--
-- Name: transactions_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.transactions_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.transactions_id_seq OWNER TO postgres;

--
-- Name: transactions_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.transactions_id_seq OWNED BY public.transactions.id;


--
-- Name: users; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.users (
    id integer NOT NULL,
    email text NOT NULL,
    password_hash text NOT NULL,
    full_name text,
    created_at timestamp with time zone DEFAULT now()
);
ALTER TABLE ONLY public.users ALTER COLUMN id SET (pg_attver=70242648);
ALTER TABLE ONLY public.users ALTER COLUMN email SET (pg_attver=70242648);
ALTER TABLE ONLY public.users ALTER COLUMN password_hash SET (pg_attver=70242648);
ALTER TABLE ONLY public.users ALTER COLUMN full_name SET (pg_attver=70242648);
ALTER TABLE ONLY public.users ALTER COLUMN created_at SET (pg_attver=70242648);


ALTER TABLE public.users OWNER TO postgres;

--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER SEQUENCE public.users_id_seq OWNER TO postgres;

--
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;


--
-- Name: audit_log id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.audit_log ALTER COLUMN id SET DEFAULT nextval('public.audit_log_id_seq'::regclass);


--
-- Name: documents id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.documents ALTER COLUMN id SET DEFAULT nextval('public.documents_id_seq'::regclass);


--
-- Name: exchange_rates id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.exchange_rates ALTER COLUMN id SET DEFAULT nextval('public.exchange_rates_id_seq'::regclass);


--
-- Name: payees id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.payees ALTER COLUMN id SET DEFAULT nextval('public.payees_id_seq'::regclass);


--
-- Name: payment_methods id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.payment_methods ALTER COLUMN id SET DEFAULT nextval('public.payment_methods_id_seq'::regclass);


--
-- Name: payment_schedules id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.payment_schedules ALTER COLUMN id SET DEFAULT nextval('public.payment_schedules_id_seq'::regclass);


--
-- Name: project_members id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.project_members ALTER COLUMN id SET DEFAULT nextval('public.project_members_id_seq'::regclass);


--
-- Name: projects id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects ALTER COLUMN id SET DEFAULT nextval('public.projects_id_seq'::regclass);


--
-- Name: transactions id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.transactions ALTER COLUMN id SET DEFAULT nextval('public.transactions_id_seq'::regclass);


--
-- Name: users id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);


--
-- Data for Name: audit_log; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.audit_log (id, table_name, record_id, action, changed_by, changed_at) FROM stdin;
\.


--
-- Data for Name: currencies; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.currencies (code, name) FROM stdin;
XOF	Franc CFA
USD	Dollar US
EUR	Euro
\.


--
-- Data for Name: documents; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.documents (id, transaction_id, file_url, mime_type) FROM stdin;
\.


--
-- Data for Name: exchange_rates; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.exchange_rates (id, currency_from, currency_to, rate, date) FROM stdin;
\.


--
-- Data for Name: payees; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.payees (id, name, iban, swift, mobile_money) FROM stdin;
1	SOCIETE CIVILE IMMOBILIERE KIMIA	SN21 3010 0100 3365 4241 0179	CORISNDA	\N
\.


--
-- Data for Name: payment_methods; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.payment_methods (id, name) FROM stdin;
1	Virement
2	Espèces
3	Mobile Money
\.


--
-- Data for Name: payment_schedules; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.payment_schedules (id, project_id, due_date, amount_xof, paid_at, payment_method_id) FROM stdin;
\.


--
-- Data for Name: project_members; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.project_members (id, project_id, user_id, role) FROM stdin;
1	1	2	owner
2	1	3	owner
3	1	5	owner
4	1	6	owner
5	1	7	owner
6	1	8	owner
7	1	10	owner
8	1	11	owner
9	1	12	owner
10	1	13	owner
\.


--
-- Data for Name: projects; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.projects (id, name, category, budget_initial_xof, advance_xof, status, priority, is_active, details) FROM stdin;
1	Dropbox  2To	Stockage en ligne	\N	\N	\N	\N	t	\N
2	Netfilix	Divertissement	\N	\N	\N	\N	t	\N
3	Apples Music	Divertissement	\N	\N	\N	\N	t	\N
4	Apples Storage  200Go	Stockage en ligne	\N	\N	\N	\N	t	\N
5	Google  storage  100Go	Stockage en ligne	\N	\N	\N	\N	t	\N
6	Termius SSH	Pro	\N	\N	\N	\N	t	\N
7	Medium	Lecture/Education	\N	\N	\N	\N	t	\N
8	Protovpn	Securité	\N	\N	\N	\N	t	\N
9	Youtube Premium	Divertissement/Pro	\N	\N	\N	\N	t	\N
10	Audible	Lecture/Education	\N	\N	\N	\N	t	\N
11	Office 365	Pro	\N	\N	\N	\N	t	\N
12	MuslimPro	Education/Religion	\N	\N	\N	\N	t	\N
13	Xmind	Pro	\N	\N	\N	\N	t	\N
14	1password	Securité	\N	\N	\N	\N	t	\N
15	Amazone Prime	Achat	\N	\N	\N	\N	t	\N
16	ChatGPT	Pro	\N	\N	\N	\N	t	\N
17	Trello	Pro	\N	\N	\N	\N	t	\N
18	Claude AI	Pro	\N	\N	\N	\N	t	\N
19	nan	nan	\N	\N	\N	\N	t	\N
\.


--
-- Data for Name: transactions; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.transactions (id, project_id, description, amount_original, currency_original, amount_xof, exchange_rate_used, payment_method_id, payee_id, transaction_date, is_active, note) FROM stdin;
1	1	Dropbox  2To	11.00	USD	82236.00	623.000000	\N	\N	\N	t	\N
2	2	Netfilix	11.99	USD	89637.24	623.000000	\N	\N	\N	t	\N
3	3	Apples Music	4.99	USD	37305.24	623.000000	\N	\N	\N	t	\N
4	4	Apples Storage  200Go	2.99	USD	22353.24	623.000000	\N	\N	\N	t	\N
5	5	Google  storage  100Go	1.99	USD	14877.24	623.000000	\N	\N	\N	t	\N
6	6	Termius SSH	2.99	USD	22353.24	623.000000	\N	\N	\N	t	\N
7	7	Medium	4.17	USD	31174.92	623.000000	\N	\N	\N	t	\N
8	8	Protovpn	11.00	USD	82236.00	623.000000	\N	\N	\N	t	\N
9	9	Youtube Premium	7.49	USD	55995.24	623.000000	\N	\N	\N	t	\N
10	10	Audible	10.00	USD	74760.00	623.000000	\N	\N	\N	t	\N
11	11	Office 365	9.00	USD	67284.00	623.000000	\N	\N	\N	t	\N
12	13	Xmind	5.00	USD	37380.00	623.000000	\N	\N	\N	t	\N
13	14	1password	3.00	USD	22428.00	623.000000	\N	\N	\N	t	\N
14	15	Amazone Prime	7.00	USD	52332.00	623.000000	\N	\N	\N	t	\N
15	16	ChatGPT	18.00	USD	134568.00	623.000000	\N	\N	\N	t	\N
16	17	Trello	5.00	USD	37380.00	623.000000	\N	\N	\N	t	\N
17	18	Claude AI	20.00	USD	149520.00	623.000000	\N	\N	\N	t	\N
\.


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.users (id, email, password_hash, full_name, created_at) FROM stdin;
1	test@example.com	$pbkdf2-sha256$29000$.h.j1JoTgnCOEcK4t9aaEw$61XcjIvNuu5gotKMtNmSgJA86OIwqgmdsVxlXojfGs8	Test User	2026-12-10 20:12:58.972114+00
2	unit@test.com	$pbkdf2-sha256$29000$dc5Zq1XK2Xsv5Ryj9F5rjQ$EOznGDH1dpzl3eQNZqfjSULOaPR7FECaY/ZKtSeSg7A	Unit Test	2026-12-13 08:37:31.482671+00
3	proj@test.com	$pbkdf2-sha256$29000$0DrH2Nt7DwEgpBQiBGCsNQ$eXQbsMd9JlOHDHJDdNv5yblooCOMNulonX3YWjCznp8	Proj	2026-12-13 09:39:54.393727+00
5	upl@test.com	$pbkdf2-sha256$29000$SKmVEgKgNAbAOAeg9H4vJQ$il1y9aXYnBaBseiSfxYU3EJBTWcagUe8ZmfhFHaoqZc	Upl	2026-12-13 09:39:54.430108+00
6	proj018f2cbe@test.com	$pbkdf2-sha256$29000$KUUIwViLUSrl/F9rjZEyhg$JGrHW6rZMfva2O1jnqEaQiUBjKrGToeqxQ9vJyIGRgY	Proj	2026-12-13 09:43:36.070197+00
7	unitfd6288a0@test.com	$pbkdf2-sha256$29000$wbhXKsVYa01pzfnfm5MSog$FWFfIwKi4FKH.GhbYrOMzgPOPk6wsUi6pITEU0OZfh8	Unit Test	2026-12-13 09:43:36.085674+00
8	uplcee67115@test.com	$pbkdf2-sha256$29000$wfgfI.Q8p/TemzPmHANACA$I9mLHroYLX2kZVWlVnPugLxKKISaIQciHfbQfCGsw6c	Upl	2026-12-13 09:43:36.109093+00
10	test1@example.com	$pbkdf2-sha256$29000$vddaqzVGyNn7P6d0bu19zw$OFaZz2tx/9vb2mMnYL12w8GicnFo7phEHi5eP3sM2FQ	Test1	2026-12-13 09:53:59.150559+00
11	proj09cb4ab4@test.com	$pbkdf2-sha256$29000$F2JsjZHynrMWYqzVOmcMwQ$X3Rfl3lEekaXH6cvFhCz0rvDf2xVAkhS8hv7FmGVK3Q	Proj	2026-12-13 15:32:38.025468+00
12	unit80a93843@test.com	$pbkdf2-sha256$29000$RCglpJRSCkGoVeodA0DI.Q$qGZuP3zYVcuJikia6h3yor.AwM3r9/TT640UyTGhY70	Unit Test	2026-12-13 15:32:38.039407+00
13	upl987e556f@test.com	$pbkdf2-sha256$29000$PUcIgXBOiTGGsFbqHeM8xw$TM7NARGtPxitmsskzyVaKfrmwqVts/MdWLwLKNrriVs	Upl	2026-12-13 15:32:38.06068+00
\.


--
-- Name: audit_log_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.audit_log_id_seq', 1, false);


--
-- Name: documents_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.documents_id_seq', 1, false);


--
-- Name: exchange_rates_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.exchange_rates_id_seq', 1, false);


--
-- Name: payees_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.payees_id_seq', 1, true);


--
-- Name: payment_methods_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.payment_methods_id_seq', 3, true);


--
-- Name: payment_schedules_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.payment_schedules_id_seq', 1, false);


--
-- Name: project_members_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.project_members_id_seq', 10, true);


--
-- Name: projects_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.projects_id_seq', 19, true);


--
-- Name: transactions_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.transactions_id_seq', 17, true);


--
-- Name: users_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.users_id_seq', 13, true);


--
-- Name: audit_log audit_log_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.audit_log
    ADD CONSTRAINT audit_log_pkey PRIMARY KEY (id);


--
-- Name: currencies currencies_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.currencies
    ADD CONSTRAINT currencies_pkey PRIMARY KEY (code);


--
-- Name: documents documents_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_pkey PRIMARY KEY (id);


--
-- Name: exchange_rates exchange_rates_currency_from_currency_to_date_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.exchange_rates
    ADD CONSTRAINT exchange_rates_currency_from_currency_to_date_key UNIQUE (currency_from, currency_to, date);


--
-- Name: exchange_rates exchange_rates_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.exchange_rates
    ADD CONSTRAINT exchange_rates_pkey PRIMARY KEY (id);


--
-- Name: payees payees_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.payees
    ADD CONSTRAINT payees_pkey PRIMARY KEY (id);


--
-- Name: payment_methods payment_methods_name_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.payment_methods
    ADD CONSTRAINT payment_methods_name_key UNIQUE (name);


--
-- Name: payment_methods payment_methods_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.payment_methods
    ADD CONSTRAINT payment_methods_pkey PRIMARY KEY (id);


--
-- Name: payment_schedules payment_schedules_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.payment_schedules
    ADD CONSTRAINT payment_schedules_pkey PRIMARY KEY (id);


--
-- Name: project_members project_members_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.project_members
    ADD CONSTRAINT project_members_pkey PRIMARY KEY (id);


--
-- Name: projects projects_name_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_name_key UNIQUE (name);


--
-- Name: projects projects_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.projects
    ADD CONSTRAINT projects_pkey PRIMARY KEY (id);


--
-- Name: transactions transactions_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_pkey PRIMARY KEY (id);


--
-- Name: users users_email_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_email_key UNIQUE (email);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: documents documents_transaction_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_transaction_id_fkey FOREIGN KEY (transaction_id) REFERENCES public.transactions(id);


--
-- Name: exchange_rates exchange_rates_currency_from_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.exchange_rates
    ADD CONSTRAINT exchange_rates_currency_from_fkey FOREIGN KEY (currency_from) REFERENCES public.currencies(code);


--
-- Name: exchange_rates exchange_rates_currency_to_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.exchange_rates
    ADD CONSTRAINT exchange_rates_currency_to_fkey FOREIGN KEY (currency_to) REFERENCES public.currencies(code);


--
-- Name: payment_schedules payment_schedules_payment_method_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.payment_schedules
    ADD CONSTRAINT payment_schedules_payment_method_id_fkey FOREIGN KEY (payment_method_id) REFERENCES public.payment_methods(id);


--
-- Name: payment_schedules payment_schedules_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.payment_schedules
    ADD CONSTRAINT payment_schedules_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- Name: project_members project_members_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.project_members
    ADD CONSTRAINT project_members_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id) ON DELETE CASCADE;


--
-- Name: project_members project_members_user_fk; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.project_members
    ADD CONSTRAINT project_members_user_fk FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE CASCADE;


--
-- Name: transactions transactions_currency_original_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_currency_original_fkey FOREIGN KEY (currency_original) REFERENCES public.currencies(code);


--
-- Name: transactions transactions_payee_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_payee_id_fkey FOREIGN KEY (payee_id) REFERENCES public.payees(id);


--
-- Name: transactions transactions_payment_method_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_payment_method_id_fkey FOREIGN KEY (payment_method_id) REFERENCES public.payment_methods(id);


--
-- Name: transactions transactions_project_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.transactions
    ADD CONSTRAINT transactions_project_id_fkey FOREIGN KEY (project_id) REFERENCES public.projects(id);


--
-- PostgreSQL database dump complete
--

\unrestrict kpFKqZUB7XBbRjZ98FJa4ByRoJ8N0Dnbh1dgWp5zfuJrX8R2kIgtMbeMQ4nVghS

