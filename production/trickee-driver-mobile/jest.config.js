const fs = require('fs');
const path = require('path');
const product = fs.existsSync(path.join(__dirname, 'node_modules/@trickee/driver-product'))
  ? '<rootDir>/node_modules/@trickee/driver-product'
  : '<rootDir>/../trickee-frontend/product';
module.exports = {
  moduleNameMapper: {
    '^react$': '<rootDir>/node_modules/react',
    '^react/(.*)$': '<rootDir>/node_modules/react/$1',
    '^@trickee/driver-product/(.*)$': product + '/$1',
  },
  preset: 'react-native',
  testMatch: ['**/__tests__/**/*.test.[jt]s?(x)'],
  transformIgnorePatterns: [
    'node_modules/(?!((jest-)?react-native|@react-native(-community)?|@trickee/driver-product|decode-uri-component)/)',
  ],
};
