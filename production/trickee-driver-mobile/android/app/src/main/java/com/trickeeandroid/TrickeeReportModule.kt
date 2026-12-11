package com.trickeeandroid

import android.app.Activity
import android.content.Intent
import android.net.Uri
import com.facebook.react.bridge.*

/** SAF grants one chosen document; no broad storage permission or external share. */
class TrickeeReportModule(private val context: ReactApplicationContext) : ReactContextBaseJavaModule(context) {
    private var picker: Promise? = null
    private var chosen: Uri? = null
    private val requestCode = 7143

    init {
        context.addActivityEventListener(object : BaseActivityEventListener() {
            override fun onActivityResult(activity: Activity, request: Int, result: Int, data: Intent?) {
                if (request != requestCode) return
                val pending = picker ?: return
                picker = null
                chosen = if (result == Activity.RESULT_OK) data?.data?.takeIf { it.scheme == "content" } else null
                pending.resolve(chosen?.toString())
            }
        })
    }

    override fun getName() = "TrickeeReportModule"

    @ReactMethod
    fun chooseCsv(filename: String, promise: Promise) {
        val activity = currentActivity
        if (picker != null || activity == null) {
            promise.reject("report_unavailable", "Finish the current save request first.")
            return
        }
        chosen = null
        picker = promise
        try {
            activity.startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "text/csv"
                putExtra(Intent.EXTRA_TITLE, filename.replace(Regex("[^A-Za-z0-9_.-]"), "_").take(100))
            }, requestCode)
        } catch (error: Exception) {
            picker = null
            promise.reject("report_unavailable", "A document save app is unavailable.")
        }
    }

    @ReactMethod
    fun writeCsv(uri: String, text: String, promise: Promise) {
        val target = chosen
        chosen = null
        if (target == null || uri != target.toString() || text.toByteArray(Charsets.UTF_8).size > 2_000_000) {
            promise.reject("report_invalid", "Choose a document again or shorten the report period.")
            return
        }
        try {
            val stream = context.contentResolver.openOutputStream(target, "wt") ?: throw IllegalStateException()
            stream.use { it.write(text.toByteArray(Charsets.UTF_8)) }
            promise.resolve(true)
        } catch (error: Exception) {
            promise.reject("report_save_failed", "The report could not be saved. Choose a writable document.")
        }
    }

    override fun invalidate() {
        picker?.reject("report_cancelled", "The app session ended.")
        picker = null
        chosen = null
        super.invalidate()
    }
}
