export default function SkipLink({ href = '#main', children = 'Skip to main content' }) {
    return <a href={href} className="skip-link">{children}</a>;
}
