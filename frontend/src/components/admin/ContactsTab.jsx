import React from 'react';

export function ContactsTab({ contacts, tableHeaderStyle, tableCellStyle }) {
  return (
    <div>
      <h2 style={{ color: 'var(--color-white)', marginBottom: '1.5rem', fontSize: '1.6rem' }}>Contact Messages</h2>
      <div className="table-responsive-container">
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr>
              <th style={tableHeaderStyle}>Sender Name</th>
              <th style={tableHeaderStyle}>Email</th>
              <th style={tableHeaderStyle}>Message</th>
              <th style={tableHeaderStyle}>Date</th>
            </tr>
          </thead>
          <tbody>
            {contacts.map((c) => (
              <tr key={c._id}>
                <td style={tableCellStyle}>{c.first_name} {c.last_name}</td>
                <td style={tableCellStyle}>{c.email}</td>
                <td style={tableCellStyle}>{c.message}</td>
                <td style={tableCellStyle}>{new Date(c.created_at).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
