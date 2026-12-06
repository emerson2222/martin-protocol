/* Your original design tokens. Rebuild CSS: npm run build */
module.exports = Object.assign({
      theme: {
        extend: {
          colors: {
            navy: {
              DEFAULT: '#0D1F3C',
              dark: '#09162B',
              light: '#162D54',
              border: '#1F3558'
            },
            obsidian: '#14233F',
            espresso: '#122D55',
            gold: {
              DEFAULT: '#A8874A',
              hover: '#BC8528',
              text: '#C88A28',
              pill: '#F6E2B3',
              pillText: '#784F12',
              cream: '#FDF7EA',
              infoBg: '#FDF4E2',
              infoBorder: '#F2DFB6',
              deep: '#85672F',
              soft: '#D4B77A',
              muted: '#EADFC4'
            },
            canvas: '#F4F6FA',
            tablehead: '#EDF1F7',
            paper: '#FFFFFF',
            ivory: '#F8F9FB',
            champagne: '#F0F3F8',
            sand: '#DDE3EC',
            borderwarm: '#E6EAF1',
            taupe: '#41526B',
            warmgray: '#5F6B7E'
          },
          fontFamily: {
            serif: ['"Libre Caslon Text"', 'Georgia', 'serif'],
            sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
            brand: ['Montserrat', 'Inter', 'sans-serif']
          },
          boxShadow: {
            'subtle': '0 2px 14px rgba(20, 35, 63, 0.04)',
            'card': '0 10px 30px rgba(20, 35, 63, 0.07)',
            'soft': '0 1px 4px rgba(13, 31, 60, 0.04)',
            'modal': '0 24px 60px rgba(11, 29, 57, 0.28)'
          }
        }
      }
    }, {
  content: ["./templates/**/*.html", "./static/js/*.js"],
});
