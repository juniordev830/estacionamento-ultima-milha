-- Only for the disposable cidade360_ci database.
CREATE ROLE cidade360_reader LOGIN PASSWORD :'reader_password';
GRANT USAGE ON SCHEMA public TO cidade360_reader;
GRANT SELECT (id, name, state_code, country_code, ibge_code)
    ON TABLE public.cities TO cidade360_reader;
