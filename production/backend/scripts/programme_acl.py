from sqlalchemy import text


def private_table(conn, name):
    conn.exec_driver_sql(f"REVOKE ALL ON TABLE {name} FROM PUBLIC")
    roles = conn.scalars(
        text("""SELECT DISTINCT role.rolname FROM pg_class c,LATERAL aclexplode(c.relacl) acl
        JOIN pg_roles role ON role.oid=acl.grantee WHERE c.oid=to_regclass(:name) AND acl.grantee<>c.relowner"""),
        {"name": name},
    )
    for role in roles:
        conn.exec_driver_sql(
            f"REVOKE ALL ON {name} FROM {conn.dialect.identifier_preparer.quote_identifier(role)}"
        )
