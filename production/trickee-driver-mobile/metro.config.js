const {getDefaultConfig, mergeConfig} = require('@react-native/metro-config');
const exclusionList = require('metro-config/src/defaults/exclusionList');
const fs = require('fs');
const path = require('path');
const dependencyRoot = path.dirname(path.dirname(fs.realpathSync(require.resolve('react-native/package.json'))));
const installedProduct = path.resolve(__dirname, 'node_modules/@trickee/driver-product');
const productRoot = fs.existsSync(installedProduct) ? fs.realpathSync(installedProduct) : path.resolve(__dirname, '../trickee-frontend/product');

const config = {
  maxWorkers: 2,
  watchFolders: [dependencyRoot, productRoot],
  resolver: {
    nodeModulesPaths: [path.resolve(__dirname, 'node_modules'), dependencyRoot],
    extraNodeModules: {'@trickee/driver-product': productRoot},
    resolveRequest(context, name, platform) {
      // Shared source must use the app's React, including the JSX runtime.
      return context.resolveRequest(context, name === 'react' || name.startsWith('react/') ? require.resolve(name, {paths: [__dirname]}) : name, platform);
    },
    blockList: exclusionList([
      /node_modules[\/\\].*[\/\\]android[\/\\]build[\/\\].*/,
    ]),
  },
};

module.exports = mergeConfig(getDefaultConfig(__dirname), config);
