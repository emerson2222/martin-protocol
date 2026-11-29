/* Your original design tokens. Rebuild CSS: npm run build */
module.exports = Object.assign({
      theme: {
        extend: {
          colors: {
            obsidian: '#14233F',
            espresso: '#122D55',
            gold: {
              DEFAULT: '#A8874A',
              deep: '#85672F',
              soft: '#D4B77A',
              muted: '#EADFC4'
            },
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
            'modal': '0 24px 60px rgba(11, 29, 57, 0.28)'
          }
        }
      }
    }, {
  content: ["./templates/**/*.html", "./static/js/*.js"],
});
