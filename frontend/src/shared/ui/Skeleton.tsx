import styles from './Skeleton.module.css'

type SkeletonProps = {
  width?: number | string
  height?: number | string
}

/** A grey bar in place of text that is still loading. */
export function Skeleton({ width = '100%', height = 12 }: SkeletonProps) {
  return <span aria-hidden="true" className={styles.bar} style={{ width, height }} />
}
